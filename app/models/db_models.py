# -*- coding: utf-8 -*-
"""Модели базы данных для хранения результатов парсинга."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Float, JSON, ForeignKey
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from app.database import Base


class ParseTask(Base):
    """Задача парсинга."""
    __tablename__ = "parse_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(50), unique=True, index=True, nullable=False)
    query = Column(String(255), nullable=False)
    cities = Column(JSON, nullable=False)
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    total_firms = Column(Integer, default=0)
    
    firms = relationship("Firm", back_populates="task", cascade="all, delete-orphan")


class Firm(Base):
    """Фирма из 2GIS."""
    __tablename__ = "firms"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("parse_tasks.id"), nullable=False)
    
    city = Column(String(100), index=True)
    address = Column(Text)
    schedule = Column(Text)
    
    phones = Column(JSON)
    email = Column(String(255))
    website = Column(String(500))
    
    vk = Column(String(500))
    telegram = Column(String(500))
    whatsapp = Column(String(500))
    youtube = Column(String(500))
    ok = Column(String(500))
    
    info = Column(JSON)
    source_url = Column(String(500))
    
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location = Column(Geometry('POINT', srid=4326), nullable=True)
    
    parsed_at = Column(DateTime, default=datetime.utcnow)
    
    task = relationship("ParseTask", back_populates="firms")


class City(Base):
    """Города для быстрого поиска."""
    __tablename__ = "cities"
    
    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(100), unique=True, index=True)
    name = Column(String(100), index=True)
    region = Column(String(100), nullable=True)
    
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    center = Column(Geometry('POINT', srid=4326), nullable=True)