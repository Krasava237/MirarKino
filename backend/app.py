# backend/app.py
"""
Основной файл Flask-приложения MirarKino.
"""

from flask import Flask, jsonify
from database import db, init_app
from models import User, Movie, Clip, WatchHistory, SavedMovie, LikedClip


def create_app():
    """
    Factory-функция для создания и настройки Flask-приложения.
    
    :return: настроенный экземпляр Flask app
    """
    app = Flask(__name__)
    
    # 🔐 Конфигурация базы данных
    # ⚠️ В продакшене используй переменные окружения!
    app.config['SQLALCHEMY_DATABASE_URI'] = (
        'postgresql://mirar_user:твой_надёжный_пароль_123@localhost:5432/mirarkino_db'
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = 'dev-secret-key-12345-change-in-production'
    app.config['SQLALCHEMY_ECHO'] = False  # Поставь True для отладки SQL-запросов
    
    # 🔗 Инициализируем SQLAlchemy
    init_app(app)
    
    # 🌐 Пример маршрута для проверки работы
    @app.route('/')
    def index():
        return jsonify({
            'status': 'ok',
            'message': 'MirarKino API работает!',
            'tables': ['users', 'movies', 'clips', 'watch_history', 'saved_movies', 'liked_clips']
        })
    
    @app.route('/health')
    def health_check():
        """Проверка подключения к базе данных"""
        try:
            db.session.execute('SELECT 1')
            return jsonify({'status': 'healthy', 'database': 'connected'}), 200
        except Exception as e:
            return jsonify({'status': 'unhealthy', 'error': str(e)}), 500
    
    # 📦 Здесь можно добавить blueprints с маршрутами
    # from routes.main import main_bp
    # app.register_blueprint(main_bp)
    
    return app


# Создаём экземпляр приложения для запуска через python app.py
app = create_app()


if __name__ == '__main__':
    # 🔧 Запуск сервера для разработки
    # debug=True включает авто-перезагрузку при изменении кода
    app.run(debug=True, host='127.0.0.1', port=5000)