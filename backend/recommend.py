from sqlalchemy import desc

from models import Clip, LikedClip, Movie, SavedMovie, WatchHistory, db


class RecommendationSystem:
    """Small recommendation helpers for movies and clips."""

    @staticmethod
    def get_trending_movies(limit=10):
        return Movie.query.order_by(desc(Movie.views), desc(Movie.rating)).limit(limit).all()

    @staticmethod
    def get_top_rated_movies(limit=10):
        return Movie.query.order_by(desc(Movie.rating), desc(Movie.views)).limit(limit).all()

    @staticmethod
    def get_user_preferences(user_id):
        watched_movies = (
            db.session.query(Movie)
            .join(WatchHistory, WatchHistory.movie_id == Movie.id)
            .filter(WatchHistory.user_id == user_id)
            .all()
        )
        saved_movies = (
            db.session.query(Movie)
            .join(SavedMovie, SavedMovie.movie_id == Movie.id)
            .filter(SavedMovie.user_id == user_id)
            .all()
        )

        genre_count = {}
        for movie in watched_movies + saved_movies:
            if not movie.genre:
                continue
            for genre in [item.strip() for item in movie.genre.split(",")]:
                if genre:
                    genre_count[genre] = genre_count.get(genre, 0) + 1

        sorted_genres = sorted(genre_count.items(), key=lambda item: item[1], reverse=True)
        return [genre for genre, _count in sorted_genres[:3]]

    @staticmethod
    def get_personalized_recommendations(user_id, limit=10):
        preferences = RecommendationSystem.get_user_preferences(user_id)
        watched_ids = [item.movie_id for item in WatchHistory.query.filter_by(user_id=user_id).all()]
        saved_ids = [item.movie_id for item in SavedMovie.query.filter_by(user_id=user_id).all()]
        excluded_ids = set(watched_ids + saved_ids)

        if preferences:
            recommendations = []
            for genre in preferences:
                query = Movie.query.filter(Movie.genre.like(f"%{genre}%"))
                if excluded_ids:
                    query = query.filter(~Movie.id.in_(excluded_ids))
                recommendations.extend(
                    query.order_by(desc(Movie.rating), desc(Movie.views))
                    .limit(limit // len(preferences) + 1)
                    .all()
                )

            seen = set()
            unique = []
            for movie in recommendations:
                if movie.id not in seen:
                    seen.add(movie.id)
                    unique.append(movie)
            return unique[:limit]

        query = Movie.query
        if excluded_ids:
            query = query.filter(~Movie.id.in_(excluded_ids))
        return query.order_by(desc(Movie.rating), desc(Movie.views)).limit(limit).all()

    @staticmethod
    def get_similar_movies(movie_id, limit=5):
        movie = db.session.get(Movie, movie_id)
        if not movie or not movie.genre:
            return []

        similar = []
        for genre in [item.strip() for item in movie.genre.split(",") if item.strip()]:
            similar.extend(
                Movie.query.filter(Movie.id != movie_id, Movie.genre.like(f"%{genre}%"))
                .order_by(desc(Movie.rating))
                .limit(limit)
                .all()
            )

        seen = set()
        unique = []
        for item in similar:
            if item.id not in seen:
                seen.add(item.id)
                unique.append(item)
        return unique[:limit]

    @staticmethod
    def get_personalized_clips(user_id, limit=10):
        preferences = RecommendationSystem.get_user_preferences(user_id)
        liked_clip_ids = [item.clip_id for item in LikedClip.query.filter_by(user_id=user_id).all()]

        if preferences:
            clips = []
            for genre in preferences:
                movies = Movie.query.filter(Movie.genre.like(f"%{genre}%")).all()
                for movie in movies:
                    clips.extend(Clip.query.filter_by(movie_id=movie.id).all())

            unique = []
            seen = set()
            for clip in clips:
                if clip.id not in seen and clip.id not in liked_clip_ids:
                    seen.add(clip.id)
                    unique.append(clip)

            unique.sort(key=lambda clip: clip.likes or 0, reverse=True)
            return unique[:limit]

        return Clip.query.order_by(desc(Clip.likes)).limit(limit).all()
