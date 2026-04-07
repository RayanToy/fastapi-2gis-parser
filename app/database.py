# -*- coding: utf-8 -*-
"""Настройка базы данных PostgreSQL + PostGIS."""

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

# Синхронный движок (для миграций)
SYNC_DATABASE_URL = settings.DATABASE_URL.replace(
    "postgresql://", "postgresql+psycopg2://"
)
sync_engine = create_engine(SYNC_DATABASE_URL)

# Асинхронный движок (для приложения)
ASYNC_DATABASE_URL = settings.DATABASE_URL.replace(
    "postgresql://", "postgresql+asyncpg://"
)
async_engine = create_async_engine(ASYNC_DATABASE_URL, echo=settings.DEBUG)

# Сессия
AsyncSessionLocal = sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Базовый класс для моделей
Base = declarative_base()


async def get_db():
    """Получение сессии БД."""
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    """Инициализация БД (создание таблиц)."""
    async with async_engine.begin() as conn:
        # Включаем PostGIS
        await conn.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
        await conn.run_sync(Base.metadata.create_all)