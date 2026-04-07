# -*- coding: utf-8 -*-
"""Pydantic схемы для API."""

from pydantic import BaseModel, Field, field_validator
from typing import List, Optional
from datetime import datetime

from app.models.domain import TaskStatus


class CitySchema(BaseModel):
    """Схема города."""
    slug: str
    name: str
    region: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "slug": "kazan",
                "name": "Казань",
                "region": None
            }
        }


class ParseRequestSchema(BaseModel):
    """Схема запроса на парсинг."""
    query: str = Field(..., min_length=2, max_length=200, description="Поисковый запрос")
    cities: List[str] = Field(..., min_items=1, description="Список slug городов")
    
    @field_validator('query')
    @classmethod
    def validate_query(cls, v: str) -> str:
        """Валидация запроса."""
        v = v.strip()
        if not v:
            raise ValueError("Поисковый запрос не может быть пустым")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "Строительные материалы",
                "cities": ["kazan", "moscow"]
            }
        }


class ParseResponseSchema(BaseModel):
    """Схема ответа на запрос парсинга."""
    task_id: str
    status: str
    message: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "abc12345",
                "status": "pending",
                "message": "Задача создана и поставлена в очередь"
            }
        }


class TaskStatusSchema(BaseModel):
    """Схема статуса задачи."""
    task_id: str
    status: TaskStatus
    progress: int = Field(..., ge=0, le=100, description="Процент выполнения")
    current_city: Optional[str] = None
    current_city_index: int = 0
    total_cities: int = 0
    current_page: int = 0
    total_pages: int = 0
    firms_processed: int = 0
    firms_total: int = 0
    message: Optional[str] = None
    errors: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "abc12345",
                "status": "running",
                "progress": 45,
                "current_city": "Казань",
                "current_city_index": 2,
                "total_cities": 5,
                "current_page": 3,
                "total_pages": 10,
                "firms_processed": 25,
                "firms_total": 55,
                "message": "Парсинг в процессе",
                "errors": []
            }
        }


class SocialLinksSchema(BaseModel):
    """Схема социальных ссылок."""
    vk: Optional[str] = None
    youtube: Optional[str] = None
    ok: Optional[str] = None
    telegram: Optional[str] = None
    whatsapp: Optional[str] = None


class FirmSchema(BaseModel):
    """Схема данных фирмы."""
    city: str
    address: str
    schedule: str
    phones: List[str]
    email: str
    website: str
    social: SocialLinksSchema
    info: List[str]
    source_url: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "city": "Казань",
                "address": "ул. Пушкина, д. 10",
                "schedule": "Пн-Пт: 9:00-18:00",
                "phones": ["+7 (843) 123-45-67"],
                "email": "info@example.com",
                "website": "https://example.com",
                "social": {
                    "vk": "https://vk.com/example",
                    "youtube": None,
                    "ok": None,
                    "telegram": None,
                    "whatsapp": None
                },
                "info": ["ООО", "ИНН: 1234567890"],
                "source_url": "https://2gis.ru/kazan/firm/123456"
            }
        }


class ResultsSchema(BaseModel):
    """Схема результатов парсинга."""
    task_id: str
    firms: List[FirmSchema]
    total_count: int
    page: int = 1
    per_page: int = 20
    total_pages: int = 1
    
    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "abc12345",
                "firms": [],
                "total_count": 0,
                "page": 1,
                "per_page": 20,
                "total_pages": 1
            }
        }

