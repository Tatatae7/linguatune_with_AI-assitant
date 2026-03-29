# services/ai/achievements.py
"""
Сервис достижений пользователей.
Автоматически генерирует и разблокирует достижения на основе прогресса пользователя.
"""

from sqlmodel import Session, select
from datetime import datetime
from typing import Dict, Any, List, Optional

from models.ai_models import UserAchievement, UserAnalytics
from models.users import User


# Конфигурация достижений
ACHIEVEMENTS_CONFIG = {
    # Достижения за прогресс (progress)
    "first_song": {
        "name": "Первый шаг",
        "description": "Изучите свою первую песню",
        "category": "progress",
        "targets": {"songs_learned": 1},
        "levels": ["bronze"],
    },
    "song_explorer": {
        "name": "Исследователь",
        "description": "Изучите 10 песен",
        "category": "progress",
        "targets": {"songs_learned": 10},
        "levels": ["bronze", "silver", "gold", "platinum"],
        "thresholds": [10, 25, 50, 100],
    },
    "vocabulary_master": {
        "name": "Мастер словаря",
        "description": "Выучите 100 слов",
        "category": "progress",
        "targets": {"words_learned": 100},
        "levels": ["bronze", "silver", "gold", "platinum"],
        "thresholds": [100, 250, 500, 1000],
    },
    "time_investor": {
        "name": "Преданный ученик",
        "description": "Проведите за обучением 10 часов",
        "category": "progress",
        "targets": {"study_time_minutes": 600},
        "levels": ["bronze", "silver", "gold"],
        "thresholds": [600, 1800, 3600],  # 10ч, 30ч, 60ч
    },
    "level_up": {
        "name": "Новый уровень",
        "description": "Достигните 5 уровня",
        "category": "progress",
        "targets": {"level": 5},
        "levels": ["bronze", "silver", "gold"],
        "thresholds": [5, 10, 20],
    },

    # Достижения за серии (streak)
    "week_warrior": {
        "name": "Недельный воин",
        "description": "Поддерживайте серию 7 дней",
        "category": "streak",
        "targets": {"streak_days": 7},
        "levels": ["bronze"],
    },
    "month_master": {
        "name": "Месячный мастер",
        "description": "Поддерживайте серию 30 дней",
        "category": "streak",
        "targets": {"streak_days": 30},
        "levels": ["bronze", "silver", "gold", "platinum"],
        "thresholds": [30, 60, 90, 180],
    },
    "unstoppable": {
        "name": "Неудержимый",
        "description": "Достигните серии 100 дней",
        "category": "streak",
        "targets": {"streak_days": 100},
        "levels": ["gold", "platinum"],
        "thresholds": [100, 365],
    },

    # Достижения за навыки (skill)
    "polyglot": {
        "name": "Полиглот",
        "description": "Изучайте песни на 3 разных языках",
        "category": "skill",
        "targets": {"languages_count": 3},
        "levels": ["bronze", "silver", "gold"],
        "thresholds": [3, 5, 10],
    },
    "difficulty_climber": {
        "name": "Покоритель сложностей",
        "description": "Изучите песню уровня Advanced",
        "category": "skill",
        "targets": {"advanced_songs": 1},
        "levels": ["bronze", "silver", "gold"],
        "thresholds": [1, 5, 15],
    },
    "genre_explorer": {
        "name": "Исследователь жанров",
        "description": "Изучайте песни в 5 разных жанрах",
        "category": "skill",
        "targets": {"genres_count": 5},
        "levels": ["bronze", "silver"],
        "thresholds": [5, 10],
    },

    # Социальные достижения (social) - для будущего расширения
    "trendsetter": {
        "name": "Законодатель мод",
        "description": "Будьте среди первых изучивших популярную песню",
        "category": "social",
        "targets": {"early_adopter": 1},
        "levels": ["bronze"],
    },
}


class AchievementService:
    """Сервис для управления достижениями пользователей."""

    @staticmethod
    def get_all_achievements_config() -> Dict[str, Any]:
        """Получить конфигурацию всех достижений."""
        return ACHIEVEMENTS_CONFIG

    @staticmethod
    def check_and_unlock_achievements(db: Session, user_id: int) -> List[UserAchievement]:
        """
        Проверить и разблокировать достижения пользователя на основе его прогресса.
        """
        user = db.get(User, user_id)
        if not user:
            return []

        # Получаем или создаем аналитику пользователя
        analytics = db.exec(
            select(UserAnalytics).where(UserAnalytics.user_id == user_id)
        ).first()

        if not analytics:
            # Сначала нужно провести анализ
            from services.ai.analytics import UserAnalyticsService
            result = UserAnalyticsService.analyze_user_activity(db, user_id)
            analytics = result.get("analytics")

        if not analytics:
            return []

        unlocked_achievements = []
        metrics = analytics.get_metrics_dict()

        # Данные для проверки
        user_data = {
            "songs_learned": analytics.total_songs_learned,
            "words_learned": analytics.total_words_learned,
            "study_time_minutes": analytics.total_study_time_minutes,
            "level": analytics.level,
            "streak_days": analytics.current_streak_days,
            "longest_streak": analytics.longest_streak_days,
            "languages_count": metrics.get("languages_learned", 0),
            "advanced_songs": metrics.get("songs_by_difficulty", {}).get("advanced", 0),
            "genres_count": len(metrics.get("songs_by_genre", {})),
        }

        # Проверяем каждое достижение
        for achievement_code, config in ACHIEVEMENTS_CONFIG.items():
            achievement = AchievementService._check_single_achievement(
                user_id, achievement_code, config, user_data
            )

            if achievement:
                # Сохраняем достижение в базу
                existing = db.exec(
                    select(UserAchievement).where(
                        UserAchievement.user_id == user_id,
                        UserAchievement.achievement_code == achievement_code,
                        UserAchievement.achievement_level == achievement.achievement_level,
                    )
                ).first()

                if not existing:
                    db.add(achievement)
                    unlocked_achievements.append(achievement)

        if unlocked_achievements:
            db.commit()
            for ach in unlocked_achievements:
                db.refresh(ach)

        return unlocked_achievements

    @staticmethod
    def _check_single_achievement(
        user_id: int,
        achievement_code: str,
        config: Dict[str, Any],
        user_data: Dict[str, Any],
    ) -> Optional[UserAchievement]:
        """
        Проверить конкретное достижение.
        """
        targets = config.get("targets", {})
        levels = config.get("levels", [])
        thresholds = config.get("thresholds", [1])

        # Определяем, какой параметр проверяем
        target_key = list(targets.keys())[0] if targets else None
        if not target_key:
            return None

        target_value = targets[target_key]
        current_value = user_data.get(target_key, 0)

        # Определяем уровень достижения
        achieved_level = None
        achieved_level_index = -1

        if "thresholds" in config:
            # Достижение с несколькими уровнями
            for i, threshold in enumerate(config["thresholds"]):
                if current_value >= threshold and i < len(levels):
                    achieved_level = levels[i]
                    achieved_level_index = i
        else:
            # Простое достижение без уровней
            if current_value >= target_value:
                achieved_level = levels[0] if levels else "bronze"
                achieved_level_index = 0

        if not achieved_level:
            return None

        # Проверяем, не разблокировано ли уже это достижение
        existing = UserAchievement(
            user_id=user_id,
            achievement_code=achievement_code,
            achievement_name=config["name"],
            achievement_description=config["description"],
            achievement_category=config["category"],
            achievement_level=achieved_level,
            progress_current=current_value,
            progress_target=config["thresholds"][achieved_level_index] if "thresholds" in config else target_value,
            is_unlocked=True,
            unlocked_at=datetime.now(),
        )

        return existing

    @staticmethod
    def get_user_achievements(
        db: Session,
        user_id: int,
        unlocked_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Получить все достижения пользователя.
        """
        # Сначала проверяем и разблокируем новые достижения
        AchievementService.check_and_unlock_achievements(db, user_id)

        # Получаем разблокированные достижения
        query = select(UserAchievement).where(UserAchievement.user_id == user_id)
        if unlocked_only:
            query = query.where(UserAchievement.is_unlocked == True)

        user_achievements = db.exec(query).all()

        # Формируем полный список со статусом
        result = []
        unlocked_codes = set()

        for ach in user_achievements:
            unlocked_codes.add(f"{ach.achievement_code}_{ach.achievement_level}")
            result.append({
                "achievement_code": ach.achievement_code,
                "achievement_name": ach.achievement_name,
                "achievement_description": ach.achievement_description,
                "achievement_category": ach.achievement_category,
                "achievement_level": ach.achievement_level,
                "progress_current": ach.progress_current,
                "progress_target": ach.progress_target,
                "is_unlocked": ach.is_unlocked,
                "unlocked_at": ach.unlocked_at,
            })

        # Добавляем еще не разблокированные достижения из конфига
        for code, config in ACHIEVEMENTS_CONFIG.items():
            if "thresholds" in config:
                # Достижение с уровнями - добавляем только первый уровень как пример
                if f"{code}_{config['levels'][0]}" not in unlocked_codes:
                    result.append({
                        "achievement_code": code,
                        "achievement_name": config["name"],
                        "achievement_description": config["description"],
                        "achievement_category": config["category"],
                        "achievement_level": config["levels"][0],
                        "progress_current": 0,
                        "progress_target": config["thresholds"][0],
                        "is_unlocked": False,
                        "unlocked_at": None,
                    })
            else:
                # Простое достижение
                if f"{code}_{config['levels'][0]}" not in unlocked_codes:
                    result.append({
                        "achievement_code": code,
                        "achievement_name": config["name"],
                        "achievement_description": config["description"],
                        "achievement_category": config["category"],
                        "achievement_level": config["levels"][0],
                        "progress_current": 0,
                        "progress_target": list(config["targets"].values())[0],
                        "is_unlocked": False,
                        "unlocked_at": None,
                    })

        # Сортируем: сначала разблокированные, потом по категориям
        result.sort(key=lambda x: (not x["is_unlocked"], x["achievement_category"]))

        return result

    @staticmethod
    def get_achievements_by_category(
        db: Session,
        user_id: int,
        category: str,
    ) -> List[Dict[str, Any]]:
        """
        Получить достижения пользователя по категории.
        """
        all_achievements = AchievementService.get_user_achievements(db, user_id)
        return [
            ach for ach in all_achievements
            if ach["achievement_category"] == category
        ]

    @staticmethod
    def get_achievements_summary(db: Session, user_id: int) -> Dict[str, Any]:
        """
        Получить сводку по достижениям пользователя.
        """
        all_achievements = AchievementService.get_user_achievements(db, user_id)

        unlocked = [ach for ach in all_achievements if ach["is_unlocked"]]
        total_possible = len(ACHIEVEMENTS_CONFIG)

        # Подсчет по категориям
        categories = {}
        for ach in all_achievements:
            cat = ach["achievement_category"]
            if cat not in categories:
                categories[cat] = {"total": 0, "unlocked": 0}
            categories[cat]["total"] += 1
            if ach["is_unlocked"]:
                categories[cat]["unlocked"] += 1

        # Подсчет по уровням
        levels_count = {"bronze": 0, "silver": 0, "gold": 0, "platinum": 0}
        for ach in unlocked:
            level = ach["achievement_level"]
            if level in levels_count:
                levels_count[level] += 1

        return {
            "user_id": user_id,
            "total_achievements": len(unlocked),
            "total_possible": total_possible,
            "completion_percentage": round((len(unlocked) / max(total_possible, 1)) * 100, 2),
            "by_category": categories,
            "by_level": levels_count,
            "recent_achievements": unlocked[:5],  # Последние 5 достижений
        }
