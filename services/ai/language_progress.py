# services/ai/language_progress.py
"""
Сервис анализа прогресса по языкам.
Анализирует статистику изучения языков всеми пользователями.
"""

from sqlmodel import Session, select, func
from datetime import datetime
from typing import Dict, Any, List, Optional

from models.ai_models import (
    LanguageStatistics,
    UserAnalytics,
    DailyActivity,
)
from models.users import User
from models.songs import Song
from models.languages import Language


class LanguageProgressService:
    """Сервис для анализа прогресса изучения языков."""

    @staticmethod
    def get_or_create_language_stats(
        db: Session,
        language_code: str,
        language_name: str,
    ) -> LanguageStatistics:
        """Получить или создать статистику для языка."""
        stats = db.exec(
            select(LanguageStatistics).where(
                LanguageStatistics.language_code == language_code
            )
        ).first()

        if not stats:
            stats = LanguageStatistics(
                language_code=language_code,
                language_name=language_name,
            )
            db.add(stats)
            db.commit()
            db.refresh(stats)

        return stats

    @staticmethod
    def analyze_language_progress(
        db: Session,
        language_code: str,
    ) -> Dict[str, Any]:
        """
        Провести анализ прогресса изучения конкретного языка.
        """
        # Получаем информацию о языке
        language = db.exec(
            select(Language).where(Language.code == language_code)
        ).first()

        if not language:
            # Создаем запись о языке, если её нет
            language = Language(
                code=language_code,
                name=language_code.upper(),
                difficulty="intermediate",
            )
            db.add(language)
            db.commit()

        stats = LanguageProgressService.get_or_create_language_stats(
            db, language_code, language.name
        )

        # Считаем пользователей, изучающих этот язык
        all_users = db.exec(select(User)).all()
        users_learning = 0
        total_songs_learned = 0
        user_song_counts: Dict[int, int] = {}

        for user in all_users:
            learned_songs = user.learned_songs or []
            user_songs_on_lang = 0

            for song_id in learned_songs:
                song = db.get(Song, song_id)
                if song and song.language == language_code:
                    user_songs_on_lang += 1
                    total_songs_learned += 1

            if user_songs_on_lang > 0:
                users_learning += 1
                user_song_counts[user.id] = user_songs_on_lang

        stats.total_users_learning = users_learning
        stats.total_songs_learned = total_songs_learned

        # Распределение по сложностям
        beginner = db.exec(
            select(Song).where(
                Song.language == language_code,
                Song.difficulty == "beginner",
            )
        ).all()
        intermediate = db.exec(
            select(Song).where(
                Song.language == language_code,
                Song.difficulty == "intermediate",
            )
        ).all()
        advanced = db.exec(
            select(Song).where(
                Song.language == language_code,
                Song.difficulty == "advanced",
            )
        ).all()

        stats.beginner_count = len(beginner)
        stats.intermediate_count = len(intermediate)
        stats.advanced_count = len(advanced)

        # Расчет средней完成率 (completion rate)
        if users_learning > 0:
            total_songs_available = len(beginner) + len(intermediate) + len(advanced)
            if total_songs_available > 0:
                stats.avg_completion_rate = round(
                    (total_songs_learned / (users_learning * total_songs_available)) * 100, 2
                )
            else:
                stats.avg_completion_rate = 0.0
        else:
            stats.avg_completion_rate = 0.0

        # Топ популярных песен на этом языке
        top_songs = LanguageProgressService._get_top_songs_for_language(
            db, language_code, limit=10
        )
        stats.set_top_songs_list(top_songs)

        stats.updated_at = datetime.now()

        db.add(stats)
        db.commit()
        db.refresh(stats)

        return {
            "language_code": language_code,
            "language_name": language.name,
            "statistics": stats,
            "top_songs": top_songs,
        }

    @staticmethod
    def _get_top_songs_for_language(
        db: Session,
        language_code: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Получить топ песен для языка по количеству изучений.
        """
        all_songs = db.exec(
            select(Song).where(Song.language == language_code)
        ).all()

        song_learn_counts: Dict[int, int] = {}

        for song in all_songs:
            song_learn_counts[song.id] = 0

        # Считаем, сколько раз каждая песня была изучена
        all_users = db.exec(select(User)).all()
        for user in all_users:
            learned_songs = user.learned_songs or []
            for song_id in learned_songs:
                if song_id in song_learn_counts:
                    song_learn_counts[song_id] += 1

        # Сортируем по количеству изучений
        sorted_songs = sorted(
            song_learn_counts.items(),
            key=lambda x: x[1],
            reverse=True,
        )[:limit]

        top_songs = []
        for song_id, learn_count in sorted_songs:
            song = db.get(Song, song_id)
            if song:
                top_songs.append({
                    "song_id": song.id,
                    "title": song.title,
                    "artist": song.artist,
                    "difficulty": song.difficulty,
                    "learn_count": learn_count,
                })

        return top_songs

    @staticmethod
    def get_all_languages_summary(db: Session) -> List[Dict[str, Any]]:
        """
        Получить сводку по всем языкам.
        """
        # Получаем все языки из базы
        languages = db.exec(select(Language)).all()

        summary = []
        for lang in languages:
            stats = db.exec(
                select(LanguageStatistics).where(
                    LanguageStatistics.language_code == lang.code
                )
            ).first()

            if not stats:
                # Проводим анализ, если статистики нет
                result = LanguageProgressService.analyze_language_progress(db, lang.code)
                stats = result.get("statistics")

            if stats:
                summary.append({
                    "language_code": stats.language_code,
                    "language_name": stats.language_name,
                    "total_users_learning": stats.total_users_learning,
                    "total_songs_learned": stats.total_songs_learned,
                    "avg_completion_rate": stats.avg_completion_rate,
                    "beginner_count": stats.beginner_count,
                    "intermediate_count": stats.intermediate_count,
                    "advanced_count": stats.advanced_count,
                })

        # Сортируем по количеству пользователей
        summary.sort(key=lambda x: x["total_users_learning"], reverse=True)

        return summary

    @staticmethod
    def get_user_language_progress(
        db: Session,
        user_id: int,
    ) -> Dict[str, Any]:
        """
        Получить прогресс пользователя по каждому языку.
        """
        user = db.get(User, user_id)
        if not user:
            return {"error": "User not found"}

        learned_songs = user.learned_songs or []

        # Группируем песни по языкам
        languages_progress: Dict[str, Dict[str, Any]] = {}

        for song_id in learned_songs:
            song = db.get(Song, song_id)
            if song:
                lang = song.language
                if lang not in languages_progress:
                    languages_progress[lang] = {
                        "language_code": lang,
                        "songs_learned": 0,
                        "words_learned": 0,
                        "difficulties": {},
                        "songs": [],
                    }

                languages_progress[lang]["songs_learned"] += 1
                vocab = song.vocabulary or []
                languages_progress[lang]["words_learned"] += len(vocab)

                diff = song.difficulty
                languages_progress[lang]["difficulties"][diff] = (
                    languages_progress[lang]["difficulties"].get(diff, 0) + 1
                )

                languages_progress[lang]["songs"].append({
                    "song_id": song.id,
                    "title": song.title,
                    "artist": song.artist,
                    "difficulty": song.difficulty,
                })

        # Получаем аналитику пользователя для общего прогресса
        analytics = db.exec(
            select(UserAnalytics).where(UserAnalytics.user_id == user_id)
        ).first()

        return {
            "user_id": user_id,
            "total_languages": len(languages_progress),
            "favorite_language": analytics.favorite_language if analytics else None,
            "languages": list(languages_progress.values()),
        }

    @staticmethod
    def get_language_difficulty_distribution(
        db: Session,
        language_code: str,
    ) -> Dict[str, Any]:
        """
        Получить распределение песен по сложностям для языка.
        """
        stats = db.exec(
            select(LanguageStatistics).where(
                LanguageStatistics.language_code == language_code
            )
        ).first()

        if not stats:
            result = LanguageProgressService.analyze_language_progress(db, language_code)
            stats = result.get("statistics")

        if not stats:
            return {"error": "Language statistics not found"}

        total = stats.beginner_count + stats.intermediate_count + stats.advanced_count

        return {
            "language_code": language_code,
            "language_name": stats.language_name,
            "total_songs": total,
            "distribution": {
                "beginner": {
                    "count": stats.beginner_count,
                    "percentage": round((stats.beginner_count / max(total, 1)) * 100, 2),
                },
                "intermediate": {
                    "count": stats.intermediate_count,
                    "percentage": round((stats.intermediate_count / max(total, 1)) * 100, 2),
                },
                "advanced": {
                    "count": stats.advanced_count,
                    "percentage": round((stats.advanced_count / max(total, 1)) * 100, 2),
                },
            },
        }
