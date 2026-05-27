from datetime import datetime, timedelta, timezone
import hashlib
import mimetypes
import os
import re

from flask import Flask, jsonify, request, send_file, send_from_directory, session
from flask_cors import CORS
from sqlalchemy import desc, func, text

from database import db, init_app
from models import Clip, LikedClip, Movie, SavedMovie, User, WatchHistory
from recommend import RecommendationSystem


def create_app():
    app = Flask(__name__, static_folder="static", static_url_path="")

    app.config["SECRET_KEY"] = "dev-secret-key-change-me"
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///movies.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = False
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)

    mimetypes.add_type("video/mp4", ".mp4")
    mimetypes.add_type("video/webm", ".webm")
    mimetypes.add_type("video/ogg", ".ogg")

    CORS(
        app,
        supports_credentials=True,
        origins=[
            "http://localhost:3000",
            "http://localhost:5000",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5000",
        ],
    )

    init_app(app)

    with app.app_context():
        db.create_all()

    register_routes(app)
    return app


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def current_user_id():
    return session.get("user_id")


def require_login():
    user_id = current_user_id()
    if not user_id:
        return None, (jsonify({"error": "Необходимо авторизоваться"}), 401)
    return user_id, None


def register_routes(app):
    @app.route("/health")
    def health_check():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "healthy", "database": "connected"})
        except Exception as exc:
            return jsonify({"status": "unhealthy", "error": str(exc)}), 500

    @app.route("/api/register", methods=["POST"])
    def register():
        data = request.get_json(silent=True) or {}
        username = data.get("username", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")

        if not username or not email or not password:
            return jsonify({"error": "Все поля обязательны"}), 400
        if len(username) < 3 or len(username) > 20:
            return jsonify({"error": "Имя от 3 до 20 символов"}), 400
        if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
            return jsonify({"error": "Некорректный email"}), 400
        if len(password) < 6:
            return jsonify({"error": "Пароль минимум 6 символов"}), 400
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "Email уже зарегистрирован"}), 409
        if User.query.filter_by(username=username).first():
            return jsonify({"error": "Имя пользователя уже занято"}), 409

        user = User(username=username, email=email, password=hash_password(password))
        db.session.add(user)
        db.session.commit()

        session["user_id"] = user.id
        session["user"] = user.to_dict()
        session.permanent = True

        return jsonify({"success": True, "message": "Регистрация успешна", "user": user.to_dict()}), 201

    @app.route("/api/login", methods=["POST"])
    def login():
        data = request.get_json(silent=True) or {}
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")

        user = User.query.filter_by(email=email).first()
        if not user or user.password != hash_password(password):
            return jsonify({"error": "Неверный email или пароль"}), 401

        session["user_id"] = user.id
        session["user"] = user.to_dict()
        session.permanent = True

        return jsonify({"success": True, "message": "Вход выполнен", "user": user.to_dict()})

    @app.route("/api/logout", methods=["POST"])
    def logout():
        session.clear()
        return jsonify({"success": True})

    @app.route("/api/check-auth")
    def check_auth():
        user_id = current_user_id()
        if user_id:
            user = db.session.get(User, user_id)
            if user:
                return jsonify({"authenticated": True, "user": user.to_dict()})
        return jsonify({"authenticated": False})

    @app.route("/api/movies")
    def get_movies():
        movies = Movie.query.order_by(Movie.id.asc()).all()
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/movie/<int:movie_id>")
    def get_movie(movie_id):
        movie = db.session.get(Movie, movie_id)
        if not movie:
            return jsonify({"error": "Фильм не найден"}), 404

        movie.views = (movie.views or 0) + 1
        db.session.commit()
        return jsonify(movie.to_dict())

    @app.route("/api/movie/<int:movie_id>/watch", methods=["POST"])
    def watch_movie(movie_id):
        user_id, error = require_login()
        if error:
            return error

        movie = db.session.get(Movie, movie_id)
        if not movie:
            return jsonify({"error": "Фильм не найден"}), 404

        data = request.get_json(silent=True) or {}
        watch_duration = data.get("watch_duration", 0)
        watch_history = WatchHistory.query.filter_by(user_id=user_id, movie_id=movie_id).first()

        if watch_history:
            watch_history.watched_at = datetime.now(timezone.utc)
            watch_history.watch_duration = max(watch_history.watch_duration or 0, watch_duration)
        else:
            db.session.add(
                WatchHistory(
                    user_id=user_id,
                    movie_id=movie_id,
                    watch_duration=watch_duration,
                )
            )

        movie.views = (movie.views or 0) + 1
        db.session.commit()
        return jsonify({"success": True})

    @app.route("/api/movies/trending")
    def get_trending_movies():
        movies = RecommendationSystem.get_trending_movies()
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/movies/top-rated")
    def get_top_rated_movies():
        movies = RecommendationSystem.get_top_rated_movies()
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/movies/genre/<string:genre>")
    def get_movies_by_genre(genre):
        movies = Movie.query.filter(Movie.genre.like(f"%{genre}%")).order_by(desc(Movie.rating)).all()
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/movies/search")
    def search_movies():
        query = request.args.get("q", "").strip()
        if not query:
            return jsonify([])

        movies = (
            Movie.query.filter(Movie.title.ilike(f"%{query}%"))
            .order_by(desc(Movie.rating))
            .all()
        )
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/movies/suggest")
    def suggest_movies():
        query = request.args.get("q", "").strip()
        if len(query) < 2:
            return jsonify([])

        movies = Movie.query.filter(Movie.title.ilike(f"%{query}%")).limit(5).all()
        return jsonify([{"id": movie.id, "title": movie.title} for movie in movies])

    @app.route("/api/recommendations")
    def get_recommendations():
        user_id, error = require_login()
        if error:
            return error

        movies = RecommendationSystem.get_personalized_recommendations(user_id)
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/movie/<int:movie_id>/similar")
    def get_similar_movies(movie_id):
        movies = RecommendationSystem.get_similar_movies(movie_id)
        return jsonify([movie.to_dict() for movie in movies])

    @app.route("/api/saved")
    def get_saved_movies():
        user_id, error = require_login()
        if error:
            return error

        saved = SavedMovie.query.filter_by(user_id=user_id).order_by(SavedMovie.saved_at.desc()).all()
        return jsonify([item.movie.to_dict() for item in saved if item.movie])

    @app.route("/api/saved/<int:movie_id>", methods=["POST"])
    def toggle_save_movie(movie_id):
        user_id, error = require_login()
        if error:
            return error

        if not db.session.get(Movie, movie_id):
            return jsonify({"error": "Фильм не найден"}), 404

        saved = SavedMovie.query.filter_by(user_id=user_id, movie_id=movie_id).first()
        if saved:
            db.session.delete(saved)
            db.session.commit()
            return jsonify({"saved": False, "message": "Фильм удален из сохраненных"})

        db.session.add(SavedMovie(user_id=user_id, movie_id=movie_id))
        db.session.commit()
        return jsonify({"saved": True, "message": "Фильм сохранен"})

    @app.route("/api/saved/check/<int:movie_id>")
    def check_saved(movie_id):
        user_id = current_user_id()
        if not user_id:
            return jsonify({"saved": False})

        saved = SavedMovie.query.filter_by(user_id=user_id, movie_id=movie_id).first()
        return jsonify({"saved": saved is not None})

    @app.route("/api/clips")
    def get_clips():
        clips = Clip.query.order_by(Clip.id.asc()).all()
        return jsonify([clip.to_dict() for clip in clips])

    @app.route("/api/clips/local")
    def get_local_clips():
        video_folder = os.path.join(app.root_path, "static", "videos")
        if not os.path.exists(video_folder):
            return jsonify([])

        supported_ext = (".webm", ".mp4", ".ogg", ".m4v", ".mov")
        clips = []
        for filename in sorted(os.listdir(video_folder)):
            if not filename.lower().endswith(supported_ext):
                continue

            file_path = os.path.join(video_folder, filename)
            if not os.path.isfile(file_path):
                continue

            file_format = filename.rsplit(".", 1)[-1].lower()
            title = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()
            clip_id = len(clips) + 1
            movie_id = None
            description = None
            movie_payload = None
            likes = 0

            if filename.lower() == "clip1.webm":
                clip = db.session.get(Clip, 1)
                if clip:
                    clip_id = clip.id
                    movie_id = clip.movie_id
                    likes = clip.likes or 0
                    if clip.movie:
                        movie_payload = clip.movie.to_dict()
                        title = clip.movie.title
                        description = clip.movie.description
                    else:
                        title = clip.title
                        description = clip.description

            clips.append(
                {
                    "id": clip_id,
                    "filename": filename,
                    "url": f"/videos/{filename}",
                    "size_mb": round(os.path.getsize(file_path) / (1024 * 1024), 2),
                    "title": title,
                    "description": description,
                    "format": file_format,
                    "movie_id": movie_id,
                    "movie": movie_payload,
                    "likes": likes,
                }
            )

        response = jsonify(clips)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response

    @app.route("/api/clip/<int:clip_id>")
    def get_clip(clip_id):
        clip = db.session.get(Clip, clip_id)
        if not clip:
            return jsonify({"error": "Клип не найден"}), 404
        return jsonify(clip.to_dict())

    @app.route("/api/clip/<int:clip_id>/like", methods=["POST"])
    def like_clip(clip_id):
        user_id, error = require_login()
        if error:
            return error

        clip = db.session.get(Clip, clip_id)
        if not clip:
            return jsonify({"error": "Клип не найден"}), 404

        data = request.get_json(silent=True) or {}
        should_like = data.get("liked", True)
        liked_clip = LikedClip.query.filter_by(user_id=user_id, clip_id=clip_id).first()

        if should_like and not liked_clip:
            db.session.add(LikedClip(user_id=user_id, clip_id=clip_id))
            clip.likes = (clip.likes or 0) + 1
        elif not should_like and liked_clip:
            db.session.delete(liked_clip)
            clip.likes = max(0, (clip.likes or 0) - 1)

        db.session.commit()
        return jsonify({"liked": should_like, "likes": clip.likes or 0})

    @app.route("/api/clip/<int:clip_id>/check-like")
    def check_clip_like(clip_id):
        user_id = current_user_id()
        if not user_id:
            return jsonify({"liked": False})

        liked = LikedClip.query.filter_by(user_id=user_id, clip_id=clip_id).first()
        return jsonify({"liked": liked is not None})

    @app.route("/api/clips/recommendations")
    def get_personalized_clips():
        user_id, error = require_login()
        if error:
            return error

        clips = RecommendationSystem.get_personalized_clips(user_id)
        return jsonify([clip.to_dict() for clip in clips])

    @app.route("/api/history")
    def get_watch_history():
        user_id, error = require_login()
        if error:
            return error

        history = (
            WatchHistory.query.filter_by(user_id=user_id)
            .order_by(WatchHistory.watched_at.desc())
            .limit(20)
            .all()
        )
        result = []
        for item in history:
            if item.movie:
                row = item.to_dict()
                row["movie"] = item.movie.to_dict()
                result.append(row)
        return jsonify(result)

    @app.route("/api/user/stats")
    def get_user_stats():
        user_id, error = require_login()
        if error:
            return error

        watch_count = (
            db.session.query(func.count(func.distinct(WatchHistory.movie_id)))
            .filter(WatchHistory.user_id == user_id)
            .scalar()
            or 0
        )
        saved_count = SavedMovie.query.filter_by(user_id=user_id).count()
        liked_count = LikedClip.query.filter_by(user_id=user_id).count()

        favorite = (
            db.session.query(Movie.genre, func.count(Movie.genre).label("count"))
            .join(SavedMovie, SavedMovie.movie_id == Movie.id)
            .filter(SavedMovie.user_id == user_id, Movie.genre.isnot(None))
            .group_by(Movie.genre)
            .order_by(desc("count"))
            .first()
        )

        return jsonify(
            {
                "watch_count": watch_count,
                "saved_count": saved_count,
                "liked_count": liked_count,
                "favorite_genre": favorite[0] if favorite else "не определен",
            }
        )

    @app.route("/videos/<path:filename>")
    def serve_videos(filename):
        file_path = os.path.join(app.root_path, "static", "videos", filename)
        if not os.path.exists(file_path):
            return jsonify({"error": f"Файл не найден: {filename}"}), 404
        return send_file(file_path, conditional=True, mimetype=mimetypes.guess_type(filename)[0])

    @app.route("/images/<path:filename>")
    def serve_images(filename):
        return send_from_directory(os.path.join(app.root_path, "static", "images"), filename)

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        if path.startswith(("api/", "images/", "videos/")):
            return jsonify({"error": "Not found"}), 404

        static_folder = app.static_folder
        if path and os.path.exists(os.path.join(static_folder, path)):
            return send_from_directory(static_folder, path)

        index_path = os.path.join(static_folder, "index.html")
        if os.path.exists(index_path):
            return send_from_directory(static_folder, "index.html")

        return jsonify({"status": "ok", "message": "MirarKino API работает"})


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
