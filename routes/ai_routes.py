# routes/ai_routes.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from typing import Optional
from datetime import datetime

from database.connection import get_session
from services.ai.recommender import RecommenderService
from services.ai.analytics import UserAnalyticsService
from services.ai.language_progress import LanguageProgressService
from services.ai.achievements import AchievementService
from services.ai.models import (
    RecommendationsResponse,
    InteractionRequest,
    FeedbackRequest,
    SimilarSongsResponse,
    PopularSongsResponse,
    RecommendationHistoryResponse,
    InteractionLogResponse,
    # Модели для аналитики
    UserAnalyticsSummary,
    UserProgressTimelineResponse,
    DailyActivityItem,
    # Модели для языков
    LanguagesSummaryResponse,
    LanguageStatisticsItem,
    UserLanguageProgressResponse,
    DifficultyDistributionResponse,
    # Модели для достижений
    UserAchievementsResponse,
    AchievementsSummaryResponse,
    AchievementItem,
)

router = APIRouter(
    prefix="/api/recommendations",
    tags=["AI Recommendations"],
)


@router.get(
    "/user/{user_id}",
    response_model=RecommendationsResponse,
    summary="Получение персональных рекомендаций песен",
)
async def get_user_recommendations(
    user_id: int,
    limit: int = Query(
        5,
        ge=1,
        le=20,
        description="Количество рекомендаций (по умолчанию 5, максимум 20)",
    ),
    language: Optional[str] = Query(
        None,
        description="Фильтр по языку (en/es/fr/de/ru)",
    ),
    difficulty: Optional[str] = Query(
        None,
        description="Фильтр по сложности (beginner/intermediate/advanced)",
    ),
    include_viewed: bool = Query(
        False,
        description="Включать уже просмотренные/изученные песни",
    ),
    db: Session = Depends(get_session),
):
    """
    Возвращает список рекомендованных песен для конкретного пользователя
    на основе его истории изучения.
    """
    try:
        result = RecommenderService.get_recommendations(
            db=db,
            user_id=user_id,
            limit=limit,
            language=language,
            difficulty=difficulty,
            include_viewed=include_viewed,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/interaction",
    summary="Отправка данных о взаимодействии с песней",
)
async def log_interaction(
    interaction: InteractionRequest,
    db: Session = Depends(get_session),
):
    """
    Frontend отправляет данные о действиях пользователя для обучения модели
    и улучшения рекомендаций.
    """
    try:
        interaction_id = RecommenderService.log_interaction(db, interaction)
        return {
            "status": "success",
            "interaction_id": interaction_id,
            "message": "Interaction recorded",
            "processed_at": datetime.utcnow(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/popular",
    response_model=PopularSongsResponse,
    summary="Получение популярных песен (fallback)",
)
async def get_popular_songs(
    language: Optional[str] = Query(
        "en",
        description="Язык песен (en/es/fr/de/ru, по умолчанию en)",
    ),
    limit: int = Query(
        10,
        ge=1,
        le=50,
        description="Количество песен (по умолчанию 10)",
    ),
    period: str = Query(
        "week",
        description="Период популярности (day/week/month/all, по умолчанию week)",
    ),
    db: Session = Depends(get_session),
):
    """
    Для пользователей без истории изучения или как запасной вариант
    при отсутствии персонализированных рекомендаций.
    """
    try:
        items = RecommenderService.get_popular_songs(
            db=db,
            language=language,
            limit=limit,
            period=period,
        )
        return {"recommendations": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/feedback",
    summary="Обратная связь по рекомендациям",
)
async def send_feedback(
    feedback: FeedbackRequest,
    db: Session = Depends(get_session),
):
    """
    Отслеживание, как пользователь взаимодействовал с выданными рекомендациями
    (для обучения ML-модели).
    """
    try:
        feedback_id = RecommenderService.log_feedback(db, feedback)
        return {
            "status": "success",
            "feedback_id": feedback_id,
            "message": "Feedback recorded for model training",
            "model_update_scheduled": True,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/similar/{song_id}",
    response_model=SimilarSongsResponse,
    summary="Получение похожих песен для указанной",
)
async def get_similar_songs(
    song_id: int,
    limit: int = Query(
        5,
        ge=1,
        le=20,
        description="Количество похожих песен (по умолчанию 5)",
    ),
    user_id: Optional[int] = Query(
        None,
        description="ID пользователя (для исключения уже изученных песен)",
    ),
    db: Session = Depends(get_session),
):
    """
    Поиск песен, похожих на указанную (используется на странице песни).
    """
    try:
        result = RecommenderService.get_similar_songs(
            db=db,
            song_id=song_id,
            limit=limit,
            user_id=user_id,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/history/{user_id}",
    response_model=RecommendationHistoryResponse,
    summary="История выданных рекомендаций (для визуализации)",
)
async def get_recommendation_history(
    user_id: int,
    limit: int = Query(20, ge=1, le=200, description="Сколько записей вернуть"),
    db: Session = Depends(get_session),
):
    """
    Возвращает историю выдачи рекомендаций из таблицы song_recommendations.
    Удобно для демонстрации работы интеллектуализации в Swagger.
    """
    try:
        from models.ai_models import SongRecommendation
        from models.songs import Song
        from services.ai.models import RecommendationHistoryItem

        stmt = (
            select(SongRecommendation, Song)
            .join(Song, SongRecommendation.song_id == Song.id)
            .where(SongRecommendation.user_id == user_id)
            .order_by(SongRecommendation.shown_at.desc())
            .limit(limit)
        )

        rows = db.exec(stmt).all()
        history = []
        for rec, song in rows:
            history.append(
                RecommendationHistoryItem(
                    recommendation_id=rec.id or 0,
                    song_id=song.id,
                    title=song.title,
                    artist=song.artist,
                    reason=rec.reason,
                    shown_at=rec.shown_at,
                    was_viewed=rec.was_viewed,
                    was_accepted=rec.was_accepted,
                )
            )

        return {"user_id": user_id, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/interactions/{user_id}",
    response_model=InteractionLogResponse,
    summary="Логи взаимодействий пользователя (для визуализации)",
)
async def get_interactions(
    user_id: int,
    limit: int = Query(50, ge=1, le=500, description="Сколько записей вернуть"),
    db: Session = Depends(get_session),
):
    """
    Возвращает логи взаимодействий из interaction_log.
    Это результат работы сценария 5.1 (фиксация событий).
    """
    try:
        from models.ai_models import InteractionLog
        from services.ai.models import InteractionLogItem

        stmt = (
            select(InteractionLog)
            .where(InteractionLog.user_id == user_id)
            .order_by(InteractionLog.created_at.desc())
            .limit(limit)
        )
        rows = db.exec(stmt).all()
        interactions = [
            InteractionLogItem(
                interaction_id=row.id or 0,
                user_id=row.user_id,
                song_id=row.song_id,
                interaction_type=row.interaction_type,
                recommendation_id=row.recommendation_id,
                duration_seconds=row.duration_seconds,
                created_at=row.created_at,
            )
            for row in rows
        ]

        return {"user_id": user_id, "interactions": interactions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== НОВЫЕ ENDPOINTS ДЛЯ АНАЛИТИКИ И ИНТЕЛЛЕКТУАЛИЗАЦИИ ==========

# Секция аналитики пользователей
analytics_router = APIRouter(
    prefix="/api/analytics",
    tags=["User Analytics"],
)


@analytics_router.get(
    "/user/{user_id}/summary",
    response_model=UserAnalyticsSummary,
    summary="Получить сводку аналитики пользователя",
)
async def get_user_analytics_summary(
    user_id: int,
    db: Session = Depends(get_session),
):
    """
    Возвращает агрегированную аналитику пользователя:
    уровень, опыт, статистику обучения, серии активности, предпочтения.
    Данные формируются на основе анализа таблиц user_analytics и daily_activity.
    """
    try:
        result = UserAnalyticsService.get_analytics_summary(db, user_id)
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@analytics_router.get(
    "/user/{user_id}/timeline",
    response_model=UserProgressTimelineResponse,
    summary="Таймлайн прогресса пользователя за N дней",
)
async def get_user_progress_timeline(
    user_id: int,
    days: int = Query(30, ge=1, le=365, description="Количество дней для анализа"),
    db: Session = Depends(get_session),
):
    """
    Возвращает ежедневную активность пользователя за указанный период.
    Удобно для визуализации прогресса обучения.
    """
    try:
        timeline = UserAnalyticsService.get_user_progress_timeline(db, user_id, days)
        return {
            "user_id": user_id,
            "days": days,
            "timeline": timeline,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@analytics_router.post(
    "/user/{user_id}/analyze",
    summary="Провести анализ активности пользователя",
)
async def analyze_user_activity(
    user_id: int,
    db: Session = Depends(get_session),
):
    """
    Запускает полный анализ активности пользователя.
    Обновляет таблицу user_analytics на основе данных из daily_activity и interaction_log.
    Результат включает метрики по изученным песням, словам, времени обучения, предпочтениям.
    """
    try:
        result = UserAnalyticsService.analyze_user_activity(db, user_id)
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        return {
            "status": "success",
            "message": "User activity analyzed successfully",
            "data": result,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@analytics_router.post(
    "/user/{user_id}/activity",
    summary="Записать ежедневную активность",
)
async def record_daily_activity(
    user_id: int,
    songs_learned: int = Query(0, ge=0, description="Количество изученных песен"),
    words_learned: int = Query(0, ge=0, description="Количество изученных слов"),
    study_time_minutes: int = Query(0, ge=0, description="Время обучения в минутах"),
    db: Session = Depends(get_session),
):
    """
    Записывает ежедневную активность пользователя.
    Используется для отслеживания прогресса и расчета серий (streaks).
    """
    try:
        activity = UserAnalyticsService.record_daily_activity(
            db, user_id, songs_learned, words_learned, study_time_minutes
        )
        return {
            "status": "success",
            "message": "Daily activity recorded",
            "activity": {
                "date": activity.activity_date,
                "songs_learned": activity.songs_learned,
                "words_learned": activity.words_learned,
                "study_time_minutes": activity.study_time_minutes,
                "experience_gained": activity.experience_gained,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Секция аналитики по языкам
language_router = APIRouter(
    prefix="/api/languages",
    tags=["Language Analytics"],
)


@language_router.get(
    "/summary",
    response_model=LanguagesSummaryResponse,
    summary="Сводка по всем языкам",
)
async def get_all_languages_summary(
    db: Session = Depends(get_session),
):
    """
    Возвращает статистику по всем языкам:
    количество изучающих, изученные песни,完成率, распределение по сложностям.
    """
    try:
        summary = LanguageProgressService.get_all_languages_summary(db)
        return {"languages": summary}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@language_router.get(
    "/{language_code}/statistics",
    summary="Статистика по конкретному языку",
)
async def get_language_statistics(
    language_code: str,
    db: Session = Depends(get_session),
):
    """
    Возвращает детальную статистику по указанному языку.
    Анализирует таблицу language_statistics.
    """
    try:
        result = LanguageProgressService.analyze_language_progress(db, language_code)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@language_router.get(
    "/{language_code}/distribution",
    response_model=DifficultyDistributionResponse,
    summary="Распределение песен по сложностям для языка",
)
async def get_language_difficulty_distribution(
    language_code: str,
    db: Session = Depends(get_session),
):
    """
    Показывает распределение песен по уровням сложности (beginner/intermediate/advanced)
    для указанного языка.
    """
    try:
        result = LanguageProgressService.get_language_difficulty_distribution(
            db, language_code
        )
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@language_router.get(
    "/user/{user_id}/progress",
    response_model=UserLanguageProgressResponse,
    summary="Прогресс пользователя по языкам",
)
async def get_user_language_progress(
    user_id: int,
    db: Session = Depends(get_session),
):
    """
    Возвращает прогресс пользователя по каждому изучаемому языку.
    Включает количество изученных песен и слов по каждому языку.
    """
    try:
        result = LanguageProgressService.get_user_language_progress(db, user_id)
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Секция достижений
achievements_router = APIRouter(
    prefix="/api/achievements",
    tags=["User Achievements"],
)


@achievements_router.get(
    "/config",
    summary="Конфигурация всех достижений",
)
async def get_achievements_config():
    """
    Возвращает конфигурацию всех возможных достижений в системе.
    Включает названия, описания, категории и условия разблокировки.
    """
    return AchievementService.get_all_achievements_config()


@achievements_router.get(
    "/user/{user_id}",
    response_model=UserAchievementsResponse,
    summary="Все достижения пользователя",
)
async def get_user_achievements(
    user_id: int,
    unlocked_only: bool = Query(False, description="Только разблокированные достижения"),
    db: Session = Depends(get_session),
):
    """
    Возвращает все достижения пользователя с их статусом.
    Автоматически проверяет и разблокирует новые достижения.
    """
    try:
        achievements = AchievementService.get_user_achievements(db, user_id, unlocked_only)
        return {
            "user_id": user_id,
            "achievements": achievements,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@achievements_router.get(
    "/user/{user_id}/summary",
    response_model=AchievementsSummaryResponse,
    summary="Сводка по достижениям пользователя",
)
async def get_achievements_summary(
    user_id: int,
    db: Session = Depends(get_session),
):
    """
    Возвращает сводную статистику по достижениям:
    общий процент выполнения, распределение по категориям и уровням.
    """
    try:
        summary = AchievementService.get_achievements_summary(db, user_id)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@achievements_router.post(
    "/user/{user_id}/check",
    summary="Проверить и разблокировать достижения",
)
async def check_and_unlock_achievements(
    user_id: int,
    db: Session = Depends(get_session),
):
    """
    Запускает проверку достижений пользователя и разблокирует новые.
    Анализирует прогресс пользователя и сравнивает с условиями достижений.
    """
    try:
        unlocked = AchievementService.check_and_unlock_achievements(db, user_id)
        return {
            "status": "success",
            "message": f"Unlocked {len(unlocked)} new achievements",
            "unlocked_achievements": [
                {
                    "code": ach.achievement_code,
                    "name": ach.achievement_name,
                    "level": ach.achievement_level,
                    "unlocked_at": ach.unlocked_at,
                }
                for ach in unlocked
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@achievements_router.get(
    "/user/{user_id}/category/{category}",
    summary="Достижения по категории",
)
async def get_achievements_by_category(
    user_id: int,
    category: str,
    db: Session = Depends(get_session),
):
    """
    Возвращает достижения пользователя по указанной категории.
    Категории: progress, streak, skill, social.
    """
    try:
        achievements = AchievementService.get_achievements_by_category(db, user_id, category)
        return {
            "user_id": user_id,
            "category": category,
            "achievements": achievements,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== ENDPOINT ДЛЯ АССОЦИАТИВНЫХ ПРАВИЛ ==========

@router.get(
    "/association-rules/stats",
    summary="Статистика ассоциативных правил (Apriori)",
)
async def get_association_rules_stats(
    db: Session = Depends(get_session),
):
    """
    Показывает статистику по ассоциативным правилам.
    Количество пользователей, песен, частых наборов и правил.
    Использует Apriori алгоритм из лабораторной работы №5.
    """
    try:
        from services.ai.association_rules import AssociationRulesService
        
        stats = AssociationRulesService.get_association_stats(db)
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/association-rules/user/{user_id}",
    summary="Рекомендации на основе ассоциативных правил",
)
async def get_association_recommendations(
    user_id: int,
    limit: int = Query(5, ge=1, le=20, description="Количество рекомендаций"),
    min_support: float = Query(0.05, ge=0.01, le=0.5, description="Минимальная поддержка"),
    min_confidence: float = Query(0.5, ge=0.1, le=1.0, description="Минимальная достоверность"),
    min_lift: float = Query(1.0, ge=0.5, le=3.0, description="Минимальный lift"),
    db: Session = Depends(get_session),
):
    """
    Рекомендации на основе ассоциативных правил Apriori.
    Ищет паттерны "пользователи которые изучили X также изучили Y".
    
    Формулы из лабораторной №5:
    - Support: supp(X) = count(X) / N
    - Confidence: conf(A ⇒ B) = supp(A ∪ B) / supp(A)
    - Lift: lift(A ⇒ B) = supp(A ∪ B) / (supp(A) × supp(B))
    """
    try:
        from services.ai.association_rules import AssociationRulesService
        
        recommendations = AssociationRulesService.get_recommendations_for_user(
            db=db,
            user_id=user_id,
            limit=limit,
            min_support=min_support,
            min_confidence=min_confidence,
            min_lift=min_lift,
        )
        
        return {
            "user_id": user_id,
            "method": "apriori_association_rules",
            "parameters": {
                "min_support": min_support,
                "min_confidence": min_confidence,
                "min_lift": min_lift,
            },
            "recommendations": recommendations,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))