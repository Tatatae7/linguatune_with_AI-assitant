# services/ai/models.py
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

# Запросы
class InteractionRequest(BaseModel):
    user_id: int
    song_id: int
    interaction_type: str  # 'view', 'click', 'learn', 'skip', 'learn_complete'
    recommendation_id: Optional[int] = None
    duration_seconds: Optional[int] = None
    completion_percent: Optional[int] = None
    timestamp: Optional[datetime] = None
    context: Optional[Dict[str, Any]] = None

    class Config:
        schema_extra = {
            "example": {
                "user_id": 42,
                "song_id": 156,
                "interaction_type": "learn_complete",
                "duration_seconds": 180,
                "completion_percent": 100,
                "timestamp": "2026-02-26T10:30:00Z",
                "context": {
                    "device": "mobile",
                    "session_id": "abc-123-def",
                    "from_recommendation": True,
                    "recommendation_id": 789,
                },
            }
        }


class FeedbackRequest(BaseModel):
    user_id: int
    recommendation_id: int
    song_id: int
    action: str  # 'impression', 'click', 'dismiss', 'learn'
    position: int
    session_id: Optional[str] = None
    timestamp: Optional[datetime] = None

    class Config:
        schema_extra = {
            "example": {
                "user_id": 42,
                "recommendation_id": 789,
                "song_id": 156,
                "action": "click",
                "position": 1,
                "timestamp": "2026-02-26T10:31:00Z",
                "session_id": "abc-123-def",
            }
        }


# Ответы
class RecommendationItem(BaseModel):
    song_id: int
    title: str
    artist: str
    language: str
    difficulty: Optional[str] = None
    reason: str
    similarity_score: float
    vocabulary_size: Optional[int] = None
    duration_seconds: Optional[int] = None


class RecommendationsResponse(BaseModel):
    user_id: int
    recommendations: List[RecommendationItem]
    generated_at: datetime
    cache_hit: bool = False

    class Config:
        schema_extra = {
            "example": {
                "user_id": 42,
                "recommendations": [
                    {
                        "song_id": 156,
                        "title": "Imagine",
                        "artist": "John Lennon",
                        "language": "en",
                        "difficulty": "intermediate",
                        "reason": "От того же исполнителя, что и изученная вами песня",
                        "similarity_score": 0.95,
                        "vocabulary_size": 12,
                        "duration_seconds": 183,
                    },
                    {
                        "song_id": 203,
                        "title": "Let It Be",
                        "artist": "The Beatles",
                        "language": "en",
                        "difficulty": "intermediate",
                        "reason": "Похожий уровень сложности и жанр",
                        "similarity_score": 0.87,
                        "vocabulary_size": 15,
                        "duration_seconds": 243,
                    },
                ],
                "generated_at": "2026-02-26T10:30:00Z",
                "cache_hit": False,
            }
        }


class PopularSongItem(BaseModel):
    song_id: int
    title: str
    artist: str
    language: str
    difficulty: str
    learn_count: int
    learn_count_period: Optional[int] = None
    avg_rating: Optional[float] = None
    trend: str = "stable"  # 'up', 'down', 'stable'


class PopularSongsResponse(BaseModel):
    recommendations: List[PopularSongItem]

    class Config:
        schema_extra = {
            "example": {
                "recommendations": [
                    {
                        "song_id": 1,
                        "title": "Hello",
                        "artist": "Adele",
                        "language": "en",
                        "difficulty": "intermediate",
                        "learn_count": 1542,
                        "learn_count_period": 234,
                        "avg_rating": 4.8,
                        "trend": "up",
                    }
                ]
            }
        }


class SimilarSongItem(BaseModel):
    song_id: int
    title: str
    artist: str
    language: str
    similarity_reason: str
    similarity_score: float


class SimilarSongsResponse(BaseModel):
    source_song: Dict[str, Any]
    similar_songs: List[SimilarSongItem]

    class Config:
        schema_extra = {
            "example": {
                "source_song": {
                    "song_id": 156,
                    "title": "Imagine",
                    "artist": "John Lennon",
                },
                "similar_songs": [
                    {
                        "song_id": 203,
                        "title": "Let It Be",
                        "artist": "The Beatles",
                        "language": "en",
                        "similarity_reason": "Same era and genre",
                        "similarity_score": 0.92,
                    },
                    {
                        "song_id": 45,
                        "title": "Hey Jude",
                        "artist": "The Beatles",
                        "language": "en",
                        "similarity_reason": "Similar artist",
                        "similarity_score": 0.89,
                    },
                ],
            }
        }


class RecommendationHistoryItem(BaseModel):
    recommendation_id: int
    song_id: int
    title: str
    artist: str
    reason: str
    shown_at: datetime
    was_viewed: bool
    was_accepted: Optional[bool] = None


class RecommendationHistoryResponse(BaseModel):
    user_id: int
    history: List[RecommendationHistoryItem]


class InteractionLogItem(BaseModel):
    interaction_id: int
    user_id: int
    song_id: int
    interaction_type: str
    recommendation_id: Optional[int] = None
    duration_seconds: Optional[int] = None
    created_at: datetime


class InteractionLogResponse(BaseModel):
    user_id: int
    interactions: List[InteractionLogItem]


# ========== МОДЕЛИ ДЛЯ АНАЛИТИКИ И ДОСТИЖЕНИЙ ==========

class UserAnalyticsSummary(BaseModel):
    """Сводка аналитики пользователя."""
    user_id: int
    level: int
    experience_points: int
    total_songs_learned: int
    total_words_learned: int
    total_study_time_minutes: int
    current_streak_days: int
    longest_streak_days: int
    favorite_language: Optional[str] = None
    favorite_genre: Optional[str] = None
    preferred_difficulty: Optional[str] = None
    last_activity_date: Optional[datetime] = None
    metrics: Dict[str, Any] = {}

    class Config:
        schema_extra = {
            "example": {
                "user_id": 1,
                "level": 5,
                "experience_points": 4500,
                "total_songs_learned": 15,
                "total_words_learned": 187,
                "total_study_time_minutes": 320,
                "current_streak_days": 7,
                "longest_streak_days": 14,
                "favorite_language": "en",
                "favorite_genre": "Pop",
                "preferred_difficulty": "intermediate",
                "last_activity_date": "2026-03-13T10:00:00Z",
                "metrics": {
                    "languages_learned": 2,
                    "songs_by_language": {"en": 10, "es": 5},
                    "songs_by_genre": {"Pop": 8, "Rock": 7},
                    "songs_by_difficulty": {"beginner": 3, "intermediate": 10, "advanced": 2},
                    "avg_songs_per_day": 0.5,
                },
            }
        }


class DailyActivityItem(BaseModel):
    """Элемент ежедневной активности."""
    date: str
    songs_learned: int
    words_learned: int
    study_time_minutes: int
    experience_gained: int


class UserProgressTimelineResponse(BaseModel):
    """Таймлайн прогресса пользователя."""
    user_id: int
    days: int
    timeline: List[DailyActivityItem]


class LanguageStatisticsItem(BaseModel):
    """Статистика по языку."""
    language_code: str
    language_name: str
    total_users_learning: int
    total_songs_learned: int
    avg_completion_rate: float
    beginner_count: int
    intermediate_count: int
    advanced_count: int


class LanguagesSummaryResponse(BaseModel):
    """Сводка по всем языкам."""
    languages: List[LanguageStatisticsItem]


class UserLanguageProgressResponse(BaseModel):
    """Прогресс пользователя по языкам."""
    user_id: int
    total_languages: int
    favorite_language: Optional[str] = None
    languages: List[Dict[str, Any]]


class DifficultyDistributionResponse(BaseModel):
    """Распределение по сложностям."""
    language_code: str
    language_name: str
    total_songs: int
    distribution: Dict[str, Dict[str, Any]]


class AchievementItem(BaseModel):
    """Достижение пользователя."""
    achievement_code: str
    achievement_name: str
    achievement_description: str
    achievement_category: str
    achievement_level: str
    progress_current: int
    progress_target: int
    is_unlocked: bool
    unlocked_at: Optional[datetime] = None


class UserAchievementsResponse(BaseModel):
    """Все достижения пользователя."""
    user_id: int
    achievements: List[AchievementItem]


class AchievementsSummaryResponse(BaseModel):
    """Сводка по достижениям."""
    user_id: int
    total_achievements: int
    total_possible: int
    completion_percentage: float
    by_category: Dict[str, Dict[str, int]]
    by_level: Dict[str, int]
    recent_achievements: List[AchievementItem]


class VocabularyWordItem(BaseModel):
    """Элемент вокабуляра."""
    word: str
    translation: str
    language_code: str
    mastery_level: int
    times_practiced: int
    last_practiced_at: Optional[datetime] = None


class VocabularyAnalysisResponse(BaseModel):
    """Анализ вокабуляра пользователя."""
    user_id: int
    total_words: int
    words_by_language: Dict[str, int]
    avg_mastery_level: float
    words: List[VocabularyWordItem]