# models/ai_models.py
from sqlmodel import SQLModel, Field, Column, JSON, Relationship
from typing import Optional, List
from datetime import datetime
import json

# Модель для рекомендаций песен
class SongRecommendation(SQLModel, table=True):
    __tablename__ = "song_recommendations"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    song_id: int = Field(foreign_key="song.id")
    reason: str = Field(max_length=255)
    similarity_score: float = Field(default=0.0)
    shown_at: datetime = Field(default_factory=datetime.now)
    was_viewed: bool = Field(default=False)
    was_accepted: Optional[bool] = Field(default=None)

    class Config:
        arbitrary_types_allowed = True

# Модель для кэша рекомендаций
class RecommendationCache(SQLModel, table=True):
    __tablename__ = "recommendations_cache"

    cache_id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    language_code: Optional[str] = Field(default=None)
    recommendations: str = Field(default="[]")  # JSON строка
    expires_at: datetime
    created_at: datetime = Field(default_factory=datetime.now)
    access_count: int = Field(default=0)

    def get_recommendations_list(self):
        """Преобразует JSON строку в список"""
        return json.loads(self.recommendations)

    def set_recommendations_list(self, recs_list):
        """Преобразует список в JSON строку"""
        self.recommendations = json.dumps(recs_list, ensure_ascii=False)

# Модель для популярных песен (кэш)
class PopularSongsCache(SQLModel, table=True):
    __tablename__ = "popular_songs_cache"

    id: Optional[int] = Field(default=None, primary_key=True)
    period: str = Field(max_length=10)  # 'day', 'week', 'month'
    language_code: Optional[str] = Field(default=None)
    songs: str = Field(default="[]")  # JSON строка
    calculated_at: datetime = Field(default_factory=datetime.now)
    expires_at: datetime

    def get_songs_list(self):
        return json.loads(self.songs)

# Модель для лога взаимодействий
class InteractionLog(SQLModel, table=True):
    __tablename__ = "interaction_log"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    song_id: int = Field(foreign_key="song.id")
    interaction_type: str = Field(max_length=50)  # 'view', 'click', 'learn'
    recommendation_id: Optional[int] = Field(default=None)
    duration_seconds: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.now)


# ========== НОВЫЕ МОДЕЛИ ДЛЯ АНАЛИТИКИ И ИНТЕЛЛЕКТУАЛИЗАЦИИ ==========

# Модель для аналитики пользователя (агрегированные данные)
class UserAnalytics(SQLModel, table=True):
    """
    Агрегированная аналитика по пользователю.
    Создается и обновляется при анализе активности пользователя.
    """
    __tablename__ = "user_analytics"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", unique=True)
    
    # Статистика обучения
    total_songs_learned: int = Field(default=0)
    total_words_learned: int = Field(default=0)
    total_study_time_minutes: int = Field(default=0)
    
    # Активность
    current_streak_days: int = Field(default=0)
    longest_streak_days: int = Field(default=0)
    last_activity_date: Optional[datetime] = None
    
    # Уровень и прогресс
    level: int = Field(default=1)
    experience_points: int = Field(default=0)
    
    # Предпочтения
    favorite_language: Optional[str] = None
    favorite_genre: Optional[str] = None
    preferred_difficulty: Optional[str] = None
    
    # Временные метки
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    # Дополнительные метрики в JSON
    metrics: str = Field(default="{}", sa_column=Column(JSON))
    
    def get_metrics_dict(self):
        return json.loads(self.metrics)
    
    def set_metrics_dict(self, metrics_dict):
        self.metrics = json.dumps(metrics_dict, ensure_ascii=False)


# Модель для статистики по языкам
class LanguageStatistics(SQLModel, table=True):
    """
    Статистика изучения по каждому языку.
    Агрегирует данные о прогрессе пользователей по языкам.
    """
    __tablename__ = "language_statistics"

    id: Optional[int] = Field(default=None, primary_key=True)
    language_code: str = Field(max_length=10, index=True)
    language_name: str
    
    # Общая статистика
    total_users_learning: int = Field(default=0)
    total_songs_learned: int = Field(default=0)
    avg_completion_rate: float = Field(default=0.0)
    
    # Распределение по уровням сложности
    beginner_count: int = Field(default=0)
    intermediate_count: int = Field(default=0)
    advanced_count: int = Field(default=0)
    
    # Популярные песни на этом языке
    top_songs: str = Field(default="[]", sa_column=Column(JSON))
    
    # Временные метки
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    def get_top_songs_list(self):
        return json.loads(self.top_songs)
    
    def set_top_songs_list(self, songs_list):
        self.top_songs = json.dumps(songs_list, ensure_ascii=False)


# Модель для достижений пользователей
class UserAchievement(SQLModel, table=True):
    """
    Достижения пользователей, полученные в процессе обучения.
    Генерируются автоматически на основе анализа прогресса.
    """
    __tablename__ = "user_achievements"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    
    achievement_code: str = Field(max_length=50, index=True)
    achievement_name: str
    achievement_description: str
    achievement_category: str = Field(max_length=50)  # 'progress', 'streak', 'skill', 'social'
    
    # Уровень достижения (bronze, silver, gold, platinum)
    achievement_level: str = Field(default="bronze")
    
    # Прогресс достижения
    progress_current: int = Field(default=0)
    progress_target: int = Field(default=0)
    
    # Статус
    is_unlocked: bool = Field(default=False)
    unlocked_at: Optional[datetime] = None
    
    # Временные метки
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        arbitrary_types_allowed = True


# Модель для анализа вокабуляра
class VocabularyAnalysis(SQLModel, table=True):
    """
    Анализ изученного вокабуляра пользователя.
    Содержит слова, которые пользователь выучил через песни.
    """
    __tablename__ = "vocabulary_analysis"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    
    # Слово и перевод
    word: str = Field(max_length=100, index=True)
    translation: str
    language_code: str = Field(max_length=10)
    
    # Контекст изучения
    source_song_id: Optional[int] = Field(default=None, foreign_key="song.id")
    
    # Статус изучения
    mastery_level: int = Field(default=0)  # 0-5, где 5 - полное освоение
    times_practiced: int = Field(default=0)
    last_practiced_at: Optional[datetime] = None
    
    # Временные метки
    first_seen_at: datetime = Field(default_factory=datetime.now)
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        arbitrary_types_allowed = True


# Модель для ежедневной активности
class DailyActivity(SQLModel, table=True):
    """
    Ежедневная активность пользователя.
    Используется для анализа паттернов обучения и расчета серий (streaks).
    """
    __tablename__ = "daily_activity"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    
    # Дата активности
    activity_date: str = Field(max_length=10, index=True)  # формат YYYY-MM-DD
    
    # Метрики активности
    songs_learned: int = Field(default=0)
    words_learned: int = Field(default=0)
    study_time_minutes: int = Field(default=0)
    experience_gained: int = Field(default=0)
    
    # Детали активности (JSON)
    activity_details: str = Field(default="{}", sa_column=Column(JSON))
    
    # Временные метки
    created_at: datetime = Field(default_factory=datetime.now)
    
    def get_activity_details_dict(self):
        return json.loads(self.activity_details)
    
    def set_activity_details_dict(self, details_dict):
        self.activity_details = json.dumps(details_dict, ensure_ascii=False)
    
    class Config:
        arbitrary_types_allowed = True