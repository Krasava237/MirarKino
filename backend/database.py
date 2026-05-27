# backend/database.py
"""
Настройка SQLAlchemy для подключения к PostgreSQL.
Используется factory pattern для избежания циклических импортов.
"""

from flask_sqlalchemy import SQLAlchemy

# Создаём объект SQLAlchemy (глобальный, но пока не привязан к приложению)
db = SQLAlchemy()


def init_app(app):
    """
    Инициализирует SQLAlchemy с данным Flask-приложением.
    
    :param app: экземпляр Flask приложения
    """
    db.init_app(app)