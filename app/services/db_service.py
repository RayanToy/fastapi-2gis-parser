# -*- coding: utf-8 -*-
"""Сервис для работы с базой данных."""

from typing import List, Optional
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models.db_models import ParseTask, Firm, City
from app.models.domain import FirmData


# Создаём движок и сессию
DATABASE_URL = settings.DATABASE_URL.replace(
    "postgresql://", "postgresql+psycopg2://"
)
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


class DBService:
    """Сервис для сохранения результатов парсинга в БД."""
    
    def __init__(self):
        self.session = SessionLocal()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.session.close()
    
    def create_task(self, task_id: str, query: str, cities: List[str]) -> ParseTask:
        """Создание задачи парсинга."""
        task = ParseTask(
            task_id=task_id,
            query=query,
            cities=cities,
            status="running"
        )
        self.session.add(task)
        self.session.commit()
        self.session.refresh(task)
        return task
    
    def get_task(self, task_id: str) -> Optional[ParseTask]:
        """Получение задачи по ID."""
        return self.session.query(ParseTask).filter(
            ParseTask.task_id == task_id
        ).first()
    
    def update_task_status(self, task_id: str, status: str, total_firms: int = 0):
        """Обновление статуса задачи."""
        task = self.get_task(task_id)
        if task:
            task.status = status
            task.total_firms = total_firms
            if status in ["completed", "failed", "cancelled"]:
                task.completed_at = datetime.utcnow()
            self.session.commit()
    
    def save_firm(self, task_id: str, firm_data: FirmData) -> Firm:
        """Сохранение фирмы в БД."""
        task = self.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        firm = Firm(
            task_id=task.id,
            city=firm_data.city,
            address=firm_data.address,
            schedule=firm_data.schedule,
            phones=firm_data.phones,
            email=firm_data.email,
            website=firm_data.website,
            vk=firm_data.social.vk if firm_data.social else None,
            telegram=firm_data.social.telegram if firm_data.social else None,
            whatsapp=firm_data.social.whatsapp if firm_data.social else None,
            youtube=firm_data.social.youtube if firm_data.social else None,
            ok=firm_data.social.ok if firm_data.social else None,
            info=firm_data.info,
            source_url=firm_data.source_url
        )
        self.session.add(firm)
        self.session.commit()
        return firm
    
    def save_firms_batch(self, task_id: str, firms_data: List[FirmData]) -> int:
        """Сохранение списка фирм."""
        task = self.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        count = 0
        for firm_data in firms_data:
            firm = Firm(
                task_id=task.id,
                city=firm_data.city,
                address=firm_data.address,
                schedule=firm_data.schedule,
                phones=firm_data.phones,
                email=firm_data.email,
                website=firm_data.website,
                vk=firm_data.social.vk if firm_data.social else None,
                telegram=firm_data.social.telegram if firm_data.social else None,
                whatsapp=firm_data.social.whatsapp if firm_data.social else None,
                youtube=firm_data.social.youtube if firm_data.social else None,
                ok=firm_data.social.ok if firm_data.social else None,
                info=firm_data.info,
                source_url=firm_data.source_url
            )
            self.session.add(firm)
            count += 1
        
        self.session.commit()
        return count
    
    def get_firms_by_task(self, task_id: str, page: int = 1, per_page: int = 20) -> List[Firm]:
        """Получение фирм по задаче с пагинацией."""
        task = self.get_task(task_id)
        if not task:
            return []
        
        offset = (page - 1) * per_page
        return self.session.query(Firm).filter(
            Firm.task_id == task.id
        ).offset(offset).limit(per_page).all()
    
    def get_firms_count(self, task_id: str) -> int:
        """Количество фирм в задаче."""
        task = self.get_task(task_id)
        if not task:
            return 0
        return self.session.query(Firm).filter(Firm.task_id == task.id).count()
    
    def get_all_firms(self, city: Optional[str] = None, limit: int = 100) -> List[Firm]:
        """Получение всех фирм."""
        query = self.session.query(Firm)
        if city:
            query = query.filter(Firm.city == city)
        return query.limit(limit).all()
    
    def get_stats(self) -> dict:
        """Статистика по БД."""
        return {
            "total_tasks": self.session.query(ParseTask).count(),
            "total_firms": self.session.query(Firm).count(),
            "total_cities": self.session.query(City).count(),
            "firms_by_city": dict(
                self.session.query(Firm.city, text("count(*)"))
                .group_by(Firm.city)
                .all()
            )
        }


# Singleton
db_service = DBService()