#!/usr/bin/env python3
# backend/init_db.py
"""
Скрипт инициализации базы данных.
Создаёт все таблицы на основе моделей в models.py.

Запуск:
    1. Активируй venv: source venv/bin/activate
    2. Запусти: python init_db.py
"""

from app import create_app
from database import db
from models import User, Movie, Clip, WatchHistory, SavedMovie, LikedClip


def init_database():
    """Создаёт все таблицы в базе данных"""
    print("🔄 Подключаемся к базе данных...")
    
    app = create_app()
    
    with app.app_context():
        try:
            # Создаём все таблицы, которые описаны в моделях
            db.create_all()
            
            print("✅ Таблицы успешно созданы в SQLite базе 'movies.db'!")
            print("\n📋 Список созданных таблиц:")
            
            # Показываем список таблиц
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            for i, table in enumerate(tables, 1):
                print(f"   {i}. {table}")
            
            print(f"\n✨ Всего таблиц: {len(tables)}")
            print("\n🎉 База данных готова к работе!")
            
        except Exception as e:
            print(f"❌ Ошибка при создании таблиц: {e}")
            raise


if __name__ == '__main__':
    init_database()
