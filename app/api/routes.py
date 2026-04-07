# -*- coding: utf-8 -*-
"""API endpoints."""

import asyncio
from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect, Query, Request
from fastapi.responses import HTMLResponse, FileResponse

from app.config import settings, CITIES_DATABASE
from app.models.schemas import (
    CitySchema, ParseRequestSchema, ParseResponseSchema,
    TaskStatusSchema, ResultsSchema, FirmSchema, SocialLinksSchema
)
from app.models.domain import ParseRequest, ParseProgress, TaskStatus
from app.core.exceptions import TaskNotFoundError, InvalidRequestError
from app.services.task_manager import task_manager
from app.services.parser import Parser2GIS
from app.services.city_resolver import CityResolver
from app.services.export import exporter
from app.api.dependencies import get_task_or_404



router = APIRouter()


def run_parser_task(task_id: str, request: ParseRequest):
    """Запуск парсинга в фоне."""
    def progress_callback(progress: ParseProgress):
        task_manager.update_progress(task_id, progress)
    
    parser = Parser2GIS(progress_callback=progress_callback)
    task_manager.set_parser(task_id, parser)
    
    result = parser.parse(request)
    
    # Экспорт в Excel
    if result.firms:
        excel_path = exporter.export_to_file(task_id, result.firms)
        result.excel_path = excel_path
    
    task_manager.set_result(task_id, result)


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Главная страница."""
    from fastapi.templating import Jinja2Templates
    from pathlib import Path
    
    # Путь к templates относительно корня проекта
    templates_dir = Path(__file__).parent.parent.parent / "templates"
    if not templates_dir.exists():
        # Альтернативный путь если запускаем из app/
        templates_dir = Path(__file__).parent.parent / "templates"
    
    templates = Jinja2Templates(directory=str(templates_dir))
    return templates.TemplateResponse("index.html", {"request": request})


@router.get("/api/v1/cities", response_model=List[CitySchema])
async def get_cities(search: Optional[str] = Query(None, description="Поиск по названию")):
    """Получение списка известных городов (для автодополнения)."""
    cities = [
        CitySchema(slug=slug, name=name, region=None)
        for slug, name in CITIES_DATABASE.items()
    ]
    
    if search:
        search_lower = search.lower()
        cities = [
            city for city in cities
            if search_lower in city.name.lower() or search_lower in city.slug.lower()
        ]
    
    # Сортировка по названию
    cities.sort(key=lambda x: x.name)
    
    return cities


@router.post("/api/v1/resolve-city")
async def resolve_city(city_name: str = Query(..., description="Название города")):
    """
    Определение slug города по названию.
    Если город есть в базе - возвращает сразу, иначе ищет через Selenium.
    """
    # Сначала проверяем базу
    for slug, name in CITIES_DATABASE.items():
        if name.lower() == city_name.lower():
            return {"slug": slug, "name": name, "source": "database"}
    
    # Проверяем, может это уже slug
    if city_name.lower() in CITIES_DATABASE:
        slug = city_name.lower()
        return {"slug": slug, "name": CITIES_DATABASE[slug], "source": "database"}
    
    # Ищем через Selenium
    slug = CityResolver.resolve(city_name)
    
    if slug:
        return {"slug": slug, "name": city_name, "source": "search"}
    else:
        raise HTTPException(
            status_code=404,
            detail=f"Город '{city_name}' не найден"
        )


@router.post("/api/v1/parse", response_model=ParseResponseSchema)
async def start_parse(request: ParseRequestSchema, background_tasks: BackgroundTasks):
    """Запуск парсинга."""
    # Валидация базовых параметров
    if not request.query or not request.query.strip():
        raise InvalidRequestError("Поисковый запрос не может быть пустым")
    
    if not request.cities:
        raise InvalidRequestError("Укажите хотя бы один город")
    
    # Обработка городов - теперь принимаем как slug, так и названия
    resolved_cities = []
    errors = []
    
    for city_item in request.cities:
        city_item = city_item.strip()
        if not city_item:
            continue
        
        # Проверяем, это slug или название
        if city_item in CITIES_DATABASE:
            # Это известный slug
            resolved_cities.append(city_item)
        else:
            # Проверяем по названию в базе
            found = False
            for slug, name in CITIES_DATABASE.items():
                if name.lower() == city_item.lower():
                    resolved_cities.append(slug)
                    found = True
                    break
            
            if not found:
                # Город не в базе - будет искаться через Selenium при парсинге
                # Добавляем как есть (название)
                resolved_cities.append(city_item)
    
    if not resolved_cities:
        raise InvalidRequestError("Не указано ни одного валидного города")
    
    # Создание запроса
    parse_request = ParseRequest(
        query=request.query.strip(),
        cities=resolved_cities
    )
    
    validation_errors = parse_request.validate()
    if validation_errors:
        raise InvalidRequestError("; ".join(validation_errors))
    
    # Создание задачи
    task_id = task_manager.create_task(parse_request)
    
    # Запуск в фоне
    background_tasks.add_task(run_parser_task, task_id, parse_request)
    
    return ParseResponseSchema(
        task_id=task_id,
        status="pending",
        message=f"Задача создана. Города для парсинга: {len(resolved_cities)}"
    )


@router.get("/api/v1/tasks/{task_id}", response_model=TaskStatusSchema)
async def get_task_status(task_id: str):
    """Получение статуса задачи."""
    task = get_task_or_404(task_id)
    
    task_dict = task_manager.get_task_dict(task_id)
    if not task_dict:
        raise TaskNotFoundError(f"Задача {task_id} не найдена")
    
    return TaskStatusSchema(**task_dict)


@router.get("/api/v1/tasks/{task_id}/results", response_model=ResultsSchema)
async def get_task_results(
    task_id: str,
    page: int = Query(1, ge=1, description="Номер страницы"),
    per_page: int = Query(20, ge=1, le=100, description="Записей на страницу")
):
    """Получение результатов парсинга."""
    task = get_task_or_404(task_id)
    
    if task.progress.status != TaskStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail="Задача еще не завершена"
        )
    
    # Пагинация
    total_count = len(task.firms)
    total_pages = (total_count + per_page - 1) // per_page
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    firms_page = task.firms[start_idx:end_idx]
    
    # Преобразование в схемы
    firms_schemas = []
    for firm in firms_page:
        firms_schemas.append(FirmSchema(
            city=firm.city,
            address=firm.address,
            schedule=firm.schedule,
            phones=firm.phones,
            email=firm.email,
            website=firm.website,
            social=SocialLinksSchema(
                vk=firm.social.vk or None,
                youtube=firm.social.youtube or None,
                ok=firm.social.ok or None,
                telegram=firm.social.telegram or None,
                whatsapp=firm.social.whatsapp or None
            ),
            info=firm.info,
            source_url=firm.source_url
        ))
    
    return ResultsSchema(
        task_id=task_id,
        firms=firms_schemas,
        total_count=total_count,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )


@router.get("/api/v1/tasks/{task_id}/download")
async def download_excel(task_id: str):
    """Скачать Excel файл с результатами."""
    task = get_task_or_404(task_id)
    
    if not task.excel_path:
        raise HTTPException(
            status_code=404,
            detail="Excel файл не найден"
        )
    
    return exporter.get_file_response(task.excel_path)


@router.delete("/api/v1/tasks/{task_id}")
async def cancel_task(task_id: str):
    """Отмена задачи."""
    success = task_manager.cancel_task(task_id)
    
    if not success:
        raise TaskNotFoundError(f"Задача {task_id} не найдена")
    
    return {"message": "Задача отменена", "task_id": task_id}


@router.websocket("/ws/tasks/{task_id}")
async def websocket_task_progress(websocket: WebSocket, task_id: str):
    """WebSocket для отслеживания прогресса в реальном времени."""
    await websocket.accept()
    
    try:
        last_status = None
        while True:
            # Проверка существования задачи
            task = task_manager.get_task(task_id)
            if not task:
                await websocket.send_json({
                    "error": "Задача не найдена"
                })
                break
            
            # Получение текущего статуса
            task_dict = task_manager.get_task_dict(task_id)
            if not task_dict:
                break
            
            # Отправка только если статус изменился
            if task_dict != last_status:
                await websocket.send_json(task_dict)
                last_status = task_dict.copy() if isinstance(task_dict, dict) else task_dict
            
            # Если задача завершена, отправляем финальное сообщение и закрываем
            if task_dict['status'] in ['completed', 'failed', 'cancelled']:
                await asyncio.sleep(1)  # Небольшая задержка перед закрытием
                break
            
            await asyncio.sleep(2)  # Обновление каждые 2 секунды
    
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"error": str(e)})
        except Exception:
            pass