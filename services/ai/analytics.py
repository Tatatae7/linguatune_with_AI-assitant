# services/ai/analytics.py
"""
Сервис аналитики пользователей.
Анализирует активность пользователей и формирует агрегированные данные.
"""

from sqlmodel import Session, select, func
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import json

from models.ai_models import (
    UserAnalytics,
    DailyActivity,
    InteractionLog,
    SongRecommendation,
    VocabularyAnalysis,
)
from models.users import User
from models.songs import Song


class UserAnalyticsService:
    """Сервис для анализа и агрегации данных пользователя."""

    @staticmethod
    def get_or_create_analytics(db: Session, user_id: int) -> UserAnalytics:
        """Получить или создать аналитику для пользователя."""
        analytics = db.exec(
            select(UserAnalytics).where(UserAnalytics.user_id == user_id)
        ).first()

        if not analytics:
            analytics = UserAnalytics(user_id=user_id)
            db.add(analytics)
            db.commit()
            db.refresh(analytics)

        return analytics

    @staticmethod
    def analyze_user_activity(db: Session, user_id: int) -> Dict[str, Any]:
        """
        Провести полный анализ активности пользователя.
        Обновляет таблицу user_analytics на основе данных из interaction_log и daily_activity.
        """
        user = db.get(User, user_id)
        if not user:
            return {"error": "User not found"}

        analytics = UserAnalyticsService.get_or_create_analytics(db, user_id)

        # Анализ изученных песен
        learned_songs = user.learned_songs or []
        analytics.total_songs_learned = len(learned_songs)

        # Подсчет слов (из вокабуляра песен)
        total_words = 0
        languages_count: Dict[str, int] = {}
        genres_count: Dict[str, int] = {}
        difficulties_count: Dict[str, int] = {}

        for song_id in learned_songs:
            song = db.get(Song, song_id)
            if song:
                vocab = song.vocabulary or []
                total_words += len(vocab)

                # Статистика по языкам
                languages_count[song.language] = languages_count.get(song.language, 0) + 1

                # Статистика по жанрам
                if song.genre:
                    genres_count[song.genre] = genres_count.get(song.genre, 0) + 1

                # Статистика по сложности
                difficulties_count[song.difficulty] = difficulties_count.get(song.difficulty, 0) + 1

        analytics.total_words_learned = total_words

        # Определение предпочтений
        if languages_count:
            analytics.favorite_language = max(languages_count, key=languages_count.get)
        if genres_count:
            analytics.favorite_genre = max(genres_count, key=genres_count.get)
        if difficulties_count:
            analytics.preferred_difficulty = max(difficulties_count, key=difficulties_count.get)

        # Анализ ежедневной активности
        activity_stmt = (
            select(DailyActivity)
            .where(DailyActivity.user_id == user_id)
            .order_by(DailyActivity.activity_date.desc())
        )
        activities = db.exec(activity_stmt).all()

        # Расчет текущей серии (streak)
        current_streak = UserAnalyticsService._calculate_streak(activities)
        analytics.current_streak_days = current_streak

        # Расчет самой длинной серии
        if current_streak > analytics.longest_streak_days:
            analytics.longest_streak_days = current_streak

        # Общее время обучения (из активности)
        total_time = sum(a.study_time_minutes for a in activities)
        analytics.total_study_time_minutes = total_time

        # Расчет уровня и опыта
        level, exp = UserAnalyticsService._calculate_level_and_exp(
            analytics.total_songs_learned,
            analytics.total_words_learned,
            analytics.total_study_time_minutes,
            analytics.longest_streak_days,
        )
        analytics.level = level
        analytics.experience_points = exp

        # Последняя дата активности
        if activities:
            try:
                analytics.last_activity_date = datetime.strptime(
                    activities[0].activity_date, "%Y-%m-%d"
                )
            except ValueError:
                analytics.last_activity_date = datetime.now()

        # Дополнительные метрики
        metrics = {
            "languages_learned": len(languages_count),
            "songs_by_language": languages_count,
            "songs_by_genre": genres_count,
            "songs_by_difficulty": difficulties_count,
            "avg_songs_per_day": round(
                len(learned_songs) / max(len(activities), 1), 2
            ),
        }
        analytics.set_metrics_dict(metrics)

        analytics.updated_at = datetime.now()

        db.add(analytics)
        db.commit()
        db.refresh(analytics)

        return {
            "user_id": user_id,
            "analytics": analytics,
            "metrics": analytics.get_metrics_dict(),
        }

    @staticmethod
    def _calculate_streak(activities: List[DailyActivity]) -> int:
        """
        Расчет текущей серии дней активности.
        """
        if not activities:
            return 0

        today = datetime.now().date()
        streak = 0

        # Проверяем, была ли активность сегодня
        today_str = today.strftime("%Y-%m-%d")
        has_today = any(a.activity_date == today_str for a in activities)

        # Если сегодня не было активности, проверяем вчерашний день
        if not has_today:
            yesterday = today - timedelta(days=1)
            yesterday_str = yesterday.strftime("%Y-%m-%d")
            if not any(a.activity_date == yesterday_str for a in activities):
                return 0

        # Считаем серию
        current_date = today if has_today else today - timedelta(days=1)

        for i in range(365):  # Максимум год
            date_str = current_date.strftime("%Y-%m-%d")
            if any(a.activity_date == date_str for a in activities):
                streak += 1
                current_date -= timedelta(days=1)
            else:
                break

        return streak

    @staticmethod
    def _calculate_level_and_exp(
        songs_learned: int,
        words_learned: int,
        study_time_minutes: int,
        longest_streak: int,
    ) -> tuple:
        """
        Расчет уровня и опыта пользователя.
        Формула: опыт = песни*100 + слова*10 + время*2 + серия*50
        Уровень = опыт // 1000 + 1
        """
        exp = (
            songs_learned * 100
            + words_learned * 10
            + study_time_minutes * 2
            + longest_streak * 50
        )
        level = (exp // 1000) + 1
        return level, exp

    @staticmethod
    def record_daily_activity(
        db: Session,
        user_id: int,
        songs_learned: int = 0,
        words_learned: int = 0,
        study_time_minutes: int = 0,
        activity_details: Optional[Dict[str, Any]] = None,
    ) -> DailyActivity:
        """
        Записать ежедневную активность пользователя.
        """
        today = datetime.now().strftime("%Y-%m-%d")

        # Проверяем, есть ли уже запись за сегодня
        existing = db.exec(
            select(DailyActivity).where(
                DailyActivity.user_id == user_id,
                DailyActivity.activity_date == today,
            )
        ).first()

        if existing:
            # Обновляем существующую запись
            existing.songs_learned += songs_learned
            existing.words_learned += words_learned
            existing.study_time_minutes += study_time_minutes

            if activity_details:
                details = existing.get_activity_details_dict()
                details.update(activity_details)
                existing.set_activity_details_dict(details)
        else:
            # Создаем новую запись
            details = activity_details or {}
            details["songs_count"] = songs_learned
            existing = DailyActivity(
                user_id=user_id,
                activity_date=today,
                songs_learned=songs_learned,
                words_learned=words_learned,
                study_time_minutes=study_time_minutes,
                experience_gained=songs_learned * 10 + words_learned * 5,
            )
            existing.set_activity_details_dict(details)
            db.add(existing)

        db.commit()
        db.refresh(existing)

        return existing

    @staticmethod
    def get_user_progress_timeline(
        db: Session,
        user_id: int,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        Получить таймлайн прогресса пользователя за последние N дней.
        """
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)

        timeline = []
        current_date = start_date

        while current_date <= end_date:
            date_str = current_date.strftime("%Y-%m-%d")
            activity = db.exec(
                select(DailyActivity).where(
                    DailyActivity.user_id == user_id,
                    DailyActivity.activity_date == date_str,
                )
            ).first()

            timeline.append({
                "date": date_str,
                "songs_learned": activity.songs_learned if activity else 0,
                "words_learned": activity.words_learned if activity else 0,
                "study_time_minutes": activity.study_time_minutes if activity else 0,
                "experience_gained": activity.experience_gained if activity else 0,
            })

            current_date += timedelta(days=1)

        return timeline

    @staticmethod
    def get_analytics_summary(db: Session, user_id: int) -> Dict[str, Any]:
        """
        Получить краткую сводку аналитики пользователя.
        """
        analytics = db.exec(
            select(UserAnalytics).where(UserAnalytics.user_id == user_id)
        ).first()

        if not analytics:
            # Если аналитики нет, проводим анализ
            result = UserAnalyticsService.analyze_user_activity(db, user_id)
            analytics = result.get("analytics")

        if not analytics:
            return {"error": "Could not create analytics"}

        return {
            "user_id": user_id,
            "level": analytics.level,
            "experience_points": analytics.experience_points,
            "total_songs_learned": analytics.total_songs_learned,
            "total_words_learned": analytics.total_words_learned,
            "total_study_time_minutes": analytics.total_study_time_minutes,
            "current_streak_days": analytics.current_streak_days,
            "longest_streak_days": analytics.longest_streak_days,
            "favorite_language": analytics.favorite_language,
            "favorite_genre": analytics.favorite_genre,
            "preferred_difficulty": analytics.preferred_difficulty,
            "last_activity_date": analytics.last_activity_date,
            "metrics": analytics.get_metrics_dict(),
        }
