import React, { useCallback, useEffect, useRef, useState } from 'react';
import MoviePlayer from '../components/MoviePlayer';
import { useAuth } from '../contexts/AuthContext';
import {
  checkClipLike,
  checkSaved,
  getLocalClips,
  likeClip,
  toggleSaveMovie
} from '../services/api';
import './Clips.css';

const API_ORIGIN = 'http://localhost:5000';

const normalizeClip = (clip, index) => {
  const url = clip.url || clip.video_url || '';
  const videoUrl = url.startsWith('http') ? url : `${API_ORIGIN}${url.startsWith('/') ? url : `/${url}`}`;

  return {
    ...clip,
    id: clip.id || index + 1,
    movie_id: clip.movie_id || clip.movie?.id || null,
    videoUrl,
    description: clip.description || `Клип из фильма ${clip.title || ''}`,
    likes: clip.likes || 0
  };
};

const Clips = () => {
  const { user } = useAuth();
  const [clips, setClips] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [likes, setLikes] = useState({});
  const [likeCounts, setLikeCounts] = useState({});
  const [saved, setSaved] = useState({});
  const [selectedMovie, setSelectedMovie] = useState(null);
  const containerRef = useRef(null);
  const videoRefs = useRef({});

  const fetchLocalClips = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const data = await getLocalClips();
      if (!Array.isArray(data) || data.length === 0) {
        setError('Папка static/videos пуста или не найдена');
        return;
      }

      const normalizedClips = data.map(normalizeClip);
      setClips(normalizedClips);
      setLikeCounts(
        Object.fromEntries(normalizedClips.map((clip) => [clip.id, clip.likes || 0]))
      );

      if (!user) {
        setLikes({});
        setSaved({});
        return;
      }

      const [likeEntries, savedEntries] = await Promise.all([
        Promise.all(
          normalizedClips.map(async (clip) => {
            const result = await checkClipLike(clip.id);
            return [clip.id, Boolean(result.liked)];
          })
        ),
        Promise.all(
          normalizedClips.map(async (clip) => {
            if (!clip.movie_id) return [clip.id, false];
            const result = await checkSaved(clip.movie_id);
            return [clip.id, Boolean(result.saved)];
          })
        )
      ]);

      setLikes(Object.fromEntries(likeEntries));
      setSaved(Object.fromEntries(savedEntries));
    } catch (err) {
      console.error('Ошибка загрузки клипов:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    fetchLocalClips();
  }, [fetchLocalClips]);

  useEffect(() => {
    if (!containerRef.current || clips.length === 0) return undefined;
    const container = containerRef.current;

    const handleScroll = () => {
      const h = container.clientHeight;
      const idx = Math.round(container.scrollTop / h);
      Object.values(videoRefs.current).forEach((video) => {
        if (video) {
          video.pause();
          video.currentTime = 0;
        }
      });
      const currentVideo = videoRefs.current[idx];
      if (currentVideo) {
        currentVideo.currentTime = 0;
        currentVideo.play().catch(() => console.warn('Autoplay blocked'));
      }
    };

    container.addEventListener('scroll', handleScroll);
    return () => container.removeEventListener('scroll', handleScroll);
  }, [clips]);

  const handleLike = async (clip) => {
    if (!user) {
      setError('Чтобы ставить лайки, нужно войти в аккаунт');
      return;
    }

    const nextLiked = !likes[clip.id];
    setLikes((prev) => ({ ...prev, [clip.id]: nextLiked }));

    const result = await likeClip(clip.id, nextLiked);
    setLikes((prev) => ({ ...prev, [clip.id]: Boolean(result.liked) }));
    setLikeCounts((prev) => ({ ...prev, [clip.id]: result.likes ?? prev[clip.id] ?? 0 }));
  };

  const handleSave = async (clip) => {
    if (!user) {
      setError('Чтобы добавлять фильмы в отложенные, нужно войти в аккаунт');
      return;
    }
    if (!clip.movie_id) return;

    const result = await toggleSaveMovie(clip.movie_id);
    setSaved((prev) => ({ ...prev, [clip.id]: Boolean(result.saved) }));
  };

  const handleOpenMovie = (clip) => {
    if (clip.movie) {
      setSelectedMovie(clip.movie);
    }
  };

  const handleClosePlayer = () => {
    setSelectedMovie(null);
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div>Загрузка клипов...</div>
      </div>
    );
  }

  if (error && clips.length === 0) {
    return (
      <div className="error-container">
        <p>{error}</p>
        <button onClick={fetchLocalClips} className="retry-button">Повторить</button>
      </div>
    );
  }

  if (clips.length === 0) {
    return (
      <div className="empty-container">
        <p>Нет доступных клипов</p>
      </div>
    );
  }

  return (
    <>
      {error && <div className="clip-inline-error">{error}</div>}
      <div className="clips-container" ref={containerRef}>
        {clips.map((clip, idx) => (
          <div key={clip.id} className="clip-item">
            <div className="clip-card">
              <div className="clip-number">#{idx + 1}</div>

              <div className="clip-video">
                <video
                  ref={(el) => { if (el) videoRefs.current[idx] = el; }}
                  muted
                  loop
                  playsInline
                  preload="auto"
                  controls
                  style={{ width: '100%', height: '100%', objectFit: 'cover', backgroundColor: '#000' }}
                  onError={() => console.warn(`Ошибка воспроизведения: ${clip.filename}`)}
                >
                  <source src={clip.videoUrl} type={`video/${clip.format}`} />
                  Ваш браузер не поддерживает видео.
                </video>
              </div>

              <div className="clip-info">
                <div className="clip-title">{clip.title || clip.filename || 'Без названия'}</div>
                <div className="clip-description">
                  {clip.description}
                </div>
                <button
                  type="button"
                  className="clip-movie-link"
                  onClick={() => handleOpenMovie(clip)}
                  disabled={!clip.movie}
                >
                  Смотреть фильм полностью
                </button>
              </div>

              <div className="clip-actions">
                <button
                  type="button"
                  className={`action-btn ${likes[clip.id] ? 'liked' : ''}`}
                  onClick={() => handleLike(clip)}
                  aria-label="Поставить лайк клипу"
                >
                  ❤️
                </button>
                <div className="likes-count">{likeCounts[clip.id] ?? clip.likes ?? 0}</div>
                <button
                  type="button"
                  className={`action-btn ${saved[clip.id] ? 'saved' : ''}`}
                  onClick={() => handleSave(clip)}
                  aria-label="Добавить фильм в отложенные"
                >
                  📌
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
      {selectedMovie && (
        <MoviePlayer movie={selectedMovie} onClose={handleClosePlayer} />
      )}
    </>
  );
};

export default Clips;
