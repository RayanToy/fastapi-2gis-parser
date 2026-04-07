# -*- coding: utf-8 -*-
"""Доменные модели (адаптированные из оригинального парсера)."""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


# -*- coding: utf-8 -*-
"""Модели базы данных для хранения результатов парсинга."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, JSON, ForeignKey
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry

import sys
sys.path.insert(0, 'D:\\project')

from app.database import Base


class ParseTask(Base):
    """Задача парсинга."""
    __tablename__ = "parse_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(50), unique=True, index=True, nullable=False)
    query = Column(String(255), nullable=False)
    cities = Column(JSON, nullable=False)  # Список городов
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    total_firms = Column(Integer, default=0)
    
    # Связь с фирмами
    firms = relationship("Firm", back_populates="task", cascade="all, delete-orphan")


class Firm(Base):
    """Фирма из 2GIS."""
    __tablename__ = "firms"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("parse_tasks.id"), nullable=False)
    
    # Основная информация
    city = Column(String(100), index=True)
    address = Column(Text)
    schedule = Column(Text)
    
    # Контакты
    phones = Column(JSON)  # Список телефонов
    email = Column(String(255))
    website = Column(String(500))
    
    # Соцсети
    vk = Column(String(500))
    telegram = Column(String(500))
    whatsapp = Column(String(500))
    youtube = Column(String(500))
    ok = Column(String(500))
    
    # Дополнительно
    info = Column(JSON)  # Список доп. информации
    source_url = Column(String(500))
    
    # Геоданные (PostGIS)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location = Column(Geometry('POINT', srid=4326), nullable=True)
    
    # Метаданные
    parsed_at = Column(DateTime, default=datetime.utcnow)
    
    # Связь с задачей
    task = relationship("ParseTask", back_populates="firms")


class City(Base):
    """Города для быстрого поиска."""
    __tablename__ = "cities"
    
    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(100), unique=True, index=True)
    name = Column(String(100), index=True)
    region = Column(String(100), nullable=True)
    
    # Центр города (PostGIS)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    center = Column(Geometry('POINT', srid=4326), nullable=True)




class TaskStatus(str, Enum):
    """Статусы задачи парсинга."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SocialNetwork(str, Enum):
    """Типы социальных сетей."""
    VK = "vk"
    YOUTUBE = "youtube"
    OK = "ok"
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    OTHER = "other"


@dataclass
class SocialLinks:
    """Ссылки на социальные сети."""
    vk: str = ""
    youtube: str = ""
    ok: str = ""
    telegram: str = ""
    whatsapp: str = ""
    
    def to_dict(self) -> Dict[str, str]:
        return {
            'VK': self.vk,
            'Youtube': self.youtube,
            'OK': self.ok,
            'Telegram': self.telegram,
            'Whatsapp': self.whatsapp
        }


@dataclass
class FirmData:
    """Данные о фирме."""
    city: str = ""
    address: str = ""
    schedule: str = ""
    phones: List[str] = field(default_factory=list)
    email: str = ""
    website: str = ""
    social: SocialLinks = field(default_factory=SocialLinks)
    info: List[str] = field(default_factory=list)
    source_url: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование в словарь для Excel."""
        return {
            'Город': self.city,
            'Адрес': self.address,
            'Расписание': self.schedule,
            'Телефоны': ' | '.join(self.phones),
            'Почта': self.email,
            'Сайт': self.website,
            **self.social.to_dict(),
            'Информация': ' | '.join(self.info)
        }


@dataclass
class ParseProgress:
    """Прогресс выполнения парсинга."""
    status: TaskStatus = TaskStatus.PENDING
    current_city: str = ""
    current_city_index: int = 0
    total_cities: int = 0
    current_page: int = 0
    total_pages: int = 0
    firms_processed: int = 0
    firms_total: int = 0
    message: str = ""
    errors: List[str] = field(default_factory=list)
    
    @property
    def progress_percent(self) -> int:
        """Процент выполнения."""
        if self.firms_total == 0:
            return 0
        return min(100, int(self.firms_processed / self.firms_total * 100))


@dataclass
class ParseRequest:
    """Запрос на парсинг."""
    query: str
    cities: List[str]
    
    def validate(self) -> List[str]:
        """Валидация запроса. Возвращает список ошибок."""
        errors = []
        if not self.query or not self.query.strip():
            errors.append("Поисковый запрос не может быть пустым")
        if not self.cities:
            errors.append("Выберите хотя бы один город")
        if len(self.query) > 200:
            errors.append("Поисковый запрос слишком длинный (макс. 200 символов)")
        return errors


@dataclass
class ParseResult:
    """Результат парсинга."""
    task_id: str
    request: ParseRequest
    firms: List[FirmData] = field(default_factory=list)
    progress: ParseProgress = field(default_factory=ParseProgress)
    excel_path: Optional[str] = None

