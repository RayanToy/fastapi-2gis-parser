# -*- coding: utf-8 -*-
"""Скрипт инициализации базы данных."""

import os
import sys

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text

# Теперь импортируем
from app.config import settings
from app.database import Base
from app.models.db_models import ParseTask, Firm, City


def init_database():
    """Создание таблиц в БД."""
    # Синхронный движок для создания таблиц
    DATABASE_URL = settings.DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg2://"
    )
    engine = create_engine(DATABASE_URL, echo=True)
    
    # Включаем PostGIS
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
        conn.commit()
        print("✅ PostGIS extension enabled")
    
    # Создаём таблицы
    Base.metadata.create_all(bind=engine)
    print("✅ Tables created successfully!")
    
    # Показываем созданные таблицы
    with engine.connect() as conn:
        result = conn.execute(text(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ))
        tables = [row[0] for row in result]
        print(f"📋 Tables in database: {tables}")


if __name__ == "__main__":
    print("🚀 Initializing database...")
    init_database()
    print("🎉 Done!")