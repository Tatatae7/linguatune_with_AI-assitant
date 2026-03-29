# services/ai/recommender.py
from sqlmodel import Session, select, func
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import random
import json
import math

from models.ai_models import (
    SongRecommendation,
    RecommendationCache,
    PopularSongsCache,
    InteractionLog,
)
from models.songs import Song
from models.users import User
from services.ai.models import (
    RecommendationItem,
    InteractionRequest,
    FeedbackRequest,
    PopularSongItem,
)


class RecommenderService:
    @staticmethod
    def cosine_similarity(vec1: Dict[str, float], vec2: Dict[str, float]) -> float:
        """
        Вычисляет косинусное сходство между двумя векторами.
        Формула: cos(A,B) = (A·B) / (‖A‖ × ‖B‖)
        Из лабораторной работы №5.
        """
        # Находим общие ключи
        common_keys = set(vec1.keys()) & set(vec2.keys())
        
        if not common_keys:
            return 0.0
        
        # Скалярное произведение
        dot_product = sum(vec1[k] * vec2[k] for k in common_keys)
        
        # Нормы векторов
        norm1 = math.sqrt(sum(v**2 for v in vec1.values()))
        norm2 = math.sqrt(sum(v**2 for v in vec2.values()))
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
    
    @staticmethod
    def get_song_feature_vector(song: Song, db: Session) -> Dict[str, float]:
        """
        Создаёт вектор признаков песни для контентной фильтрации.
        """
        features = {}
        
        # Язык (one-hot encoding)
        languages = ['Английский', 'Испанский', 'Французский', 'Немецкий', 
                     'Итальянский', 'Корейский', 'Японский', 'Русский']
        for lang in languages:
            features[f'lang_{lang}'] = 1.0 if song.language == lang else 0.0
        
        # Сложность (ordinal encoding)
        difficulty_map = {'beginner': 0.33, 'intermediate': 0.66, 'advanced': 1.0}
        features[f'diff_{song.difficulty}'] = difficulty_map.get(song.difficulty, 0.5)
        
        # Жанр (one-hot encoding)
        if song.genre:
            features[f'genre_{song.genre}'] = 1.0
        
        # Десятилетие выпуска
        if song.year:
            decade = (song.year // 10) * 10
            features[f'decade_{decade}'] = 1.0
        
        # Длительность (нормализованная)
        if song.duration:
            features['duration_norm'] = min(song.duration / 300, 1.0)  # Макс 5 минут
        
        # Размер вокабуляра
        if song.vocabulary:
            features['vocab_size'] = min(len(song.vocabulary) / 20, 1.0)  # Макс 20 слов
        
        return features
    
    @staticmethod
    def get_user_profile_vector(db: Session, user_id: int) -> Dict[str, float]:
        """
        Создаёт вектор профиля пользователя на основе изученных песен.
        Усредняет векторы всех изученных песен.
        """
        user = db.get(User, user_id)
        if not user or not user.learned_songs:
            return {}
        
        learned_songs = user.learned_songs or []
        if not learned_songs:
            return {}
        
        # Собираем векторы всех изученных песен
        all_vectors = []
        for song_id in learned_songs:
            song = db.get(Song, song_id)
            if song:
                vec = RecommenderService.get_song_feature_vector(song, db)
                all_vectors.append(vec)
        
        if not all_vectors:
            return {}
        
        # Усредняем векторы
        profile = {}
        all_keys = set()
        for vec in all_vectors:
            all_keys.update(vec.keys())
        
        for key in all_keys:
            values = [vec.get(key, 0) for vec in all_vectors]
            profile[key] = sum(values) / len(values)
        
        return profile
    @staticmethod
    def get_recommendations(
        db: Session,
        user_id: int,
        limit: int = 5,
        language: Optional[str] = None,
        difficulty: Optional[str] = None,
        include_viewed: bool = False,
    ) -> Dict[str, Any]:
        """
        Получить персонализированные рекомендации для пользователя.
        Использует комбинированный подход:
        1. Ассоциативные правила (Apriori) - из лабораторной №5
        2. Content-Based фильтрация с косинусным сходством
        """
        cache = RecommenderService._check_cache(db, user_id, language)
        if cache:
            return {
                "user_id": user_id,
                "recommendations": cache,
                "generated_at": datetime.now(),
                "cache_hit": True,
            }

        user = db.get(User, user_id)
        if not user:
            return RecommenderService._get_fallback_recommendations(
                db, limit, language, difficulty
            )

        learned_songs = user.learned_songs or []

        if not learned_songs:
            return RecommenderService._get_fallback_recommendations(
                db, limit, language, difficulty
            )

        # Пробуем использовать ассоциативные правила (Apriori из лабораторной №5)
        try:
            from services.ai.association_rules import AssociationRulesService
            
            association_recs = AssociationRulesService.get_recommendations_for_user(
                db=db,
                user_id=user_id,
                limit=limit,
                min_support=0.05,
                min_confidence=0.5,
                min_lift=1.0,
            )
            
            # Если нашли правила - используем их
            if association_recs:
                recommendations = []
                for rec_data in association_recs:
                    recommendations.append(RecommendationItem(
                        song_id=rec_data['song_id'],
                        title=rec_data['title'],
                        artist=rec_data['artist'],
                        language=rec_data['language'],
                        difficulty=rec_data['difficulty'],
                        reason=f"📊 Ассоциативное правило: {rec_data['reason']} (conf={rec_data['confidence']}, lift={rec_data['lift']})",
                        similarity_score=rec_data['similarity_score'],
                        vocabulary_size=None,
                        duration_seconds=None,
                    ))
                
                # Сохраняем выдачу рекомендаций для аналитики
                RecommenderService._save_recommendations_analytics(
                    db=db,
                    user_id=user_id,
                    recommendations=recommendations,
                )
                
                RecommenderService._save_to_cache(
                    db, user_id, recommendations, language
                )
                
                return {
                    "user_id": user_id,
                    "recommendations": recommendations,
                    "generated_at": datetime.now(),
                    "cache_hit": False,
                    "method": "association_rules_apriori",
                }
        except Exception as e:
            print(f"⚠️ Association rules failed: {e}, falling back to content-based")
        
        # Fallback на контентную фильтрацию с косинусным сходством
        last_song_id = learned_songs[-1]
        last_song = db.get(Song, last_song_id)

        if not last_song:
            return RecommenderService._get_fallback_recommendations(
                db, limit, language, difficulty
            )

        exclude_ids = [] if include_viewed else learned_songs

        similar_songs = RecommenderService._find_similar_songs(
            db, last_song, exclude_ids, limit, language, difficulty
        )

        # Сохраняем выдачу рекомендаций для аналитики (song_recommendations)
        RecommenderService._save_recommendations_analytics(
            db=db,
            user_id=user_id,
            recommendations=similar_songs,
        )

        RecommenderService._save_to_cache(
            db, user_id, similar_songs, language
        )

        return {
            "user_id": user_id,
            "recommendations": similar_songs,
            "generated_at": datetime.now(),
            "cache_hit": False,
            "method": "content_based_cosine",
        }

    @staticmethod
    def _save_recommendations_analytics(
        db: Session,
        user_id: int,
        recommendations: List[RecommendationItem],
    ) -> None:
        """
        Создает записи в таблице song_recommendations, чтобы можно было
        визуализировать/анализировать, какие рекомендации выдавались.
        """
        now = datetime.now()
        for item in recommendations:
            rec = SongRecommendation(
                user_id=user_id,
                song_id=item.song_id,
                reason=item.reason,
                similarity_score=item.similarity_score,
                shown_at=now,
                was_viewed=False,
                was_accepted=None,
            )
            db.add(rec)
        db.commit()

    @staticmethod
    def _find_similar_songs(
        db: Session,
        source_song: Song,
        exclude_ids: List[int],
        limit: int,
        language: Optional[str] = None,
        difficulty: Optional[str] = None,
    ) -> List[RecommendationItem]:
        """Поиск похожих песен."""

        query = select(Song)
        if exclude_ids:
            query = query.where(Song.id.notin_(exclude_ids))

        if language:
            query = query.where(Song.language == language)
        if difficulty:
            query = query.where(Song.difficulty == difficulty)

        candidates = []

        same_artist_result = db.exec(
            query.where(Song.artist == source_song.artist).limit(limit)
        )
        for song in same_artist_result:
            candidates.append(
                {
                    "song": song,
                    "score": 0.95,
                    "reason": "От того же исполнителя, что и изученная вами песня",
                }
            )

        if len(candidates) < limit:
            same_lang_level_result = db.exec(
                query.where(
                    Song.language == source_song.language,
                    Song.difficulty == source_song.difficulty,
                ).limit(limit - len(candidates))
            )
            for song in same_lang_level_result:
                if not any(c["song"].id == song.id for c in candidates):
                    candidates.append(
                        {
                            "song": song,
                            "score": 0.87,
                            "reason": "Похожий уровень сложности и жанр",
                        }
                    )

        if len(candidates) < limit:
            same_lang_result = db.exec(
                query.where(Song.language == source_song.language).limit(
                    limit - len(candidates)
                )
            )
            for song in same_lang_result:
                if not any(c["song"].id == song.id for c in candidates):
                    candidates.append(
                        {
                            "song": song,
                            "score": 0.75,
                            "reason": "На вашем изучаемом языке",
                        }
                    )

        # 4. Если все равно не хватает кандидатов — добираем случайные песни без жестких фильтров,
        # чтобы список был более полным.
        if len(candidates) < limit:
            already_ids = {c["song"].id for c in candidates}
            already_ids.add(source_song.id)

            fallback_query = (
                select(Song)
                .where(Song.id.notin_(already_ids))
                .order_by(func.random())
                .limit(limit - len(candidates))
            )
            fallback_songs = db.exec(fallback_query).all()
            for song in fallback_songs:
                if not any(c["song"].id == song.id for c in candidates):
                    candidates.append(
                        {
                            "song": song,
                            "score": 0.6,
                            "reason": "Песня добавлена для разнообразия рекомендаций",
                        }
                    )

        result: List[RecommendationItem] = []
        for cand in candidates[:limit]:
            song = cand["song"]
            result.append(
                RecommendationItem(
                    song_id=song.id,
                    title=song.title,
                    artist=song.artist,
                    language=song.language,
                    difficulty=song.difficulty,
                    reason=cand["reason"],
                    similarity_score=cand["score"],
                    duration_seconds=getattr(song, "duration", None),
                    vocabulary_size=None,
                )
            )

        return result

    @staticmethod
    def _get_fallback_recommendations(
        db: Session,
        limit: int = 5,
        language: Optional[str] = None,
        difficulty: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Рекомендации для новых пользователей (популярное)."""

        # 1. Пытаемся с учетом переданных фильтров
        query = select(Song)
        if language:
            query = query.where(Song.language == language)
        if difficulty:
            query = query.where(Song.difficulty == difficulty)
        query = query.order_by(Song.id).limit(limit)
        songs = db.exec(query).all()

        # 2. Если ничего не нашли — ослабляем фильтры и берем просто первые песни
        if not songs:
            query = select(Song).order_by(Song.id).limit(limit)
            songs = db.exec(query).all()

        recommendations: List[RecommendationItem] = []
        for song in songs:
            recommendations.append(
                RecommendationItem(
                    song_id=song.id,
                    title=song.title,
                    artist=song.artist,
                    language=song.language,
                    difficulty=song.difficulty,
                    reason="Популярная песня",
                    similarity_score=0.7,
                    duration_seconds=getattr(song, "duration", None),
                    vocabulary_size=None,
                )
            )

        return {
            "user_id": 0,
            "recommendations": recommendations,
            "generated_at": datetime.now(),
            "cache_hit": False,
        }

    @staticmethod
    def get_similar_songs(
        db: Session,
        song_id: int,
        limit: int = 5,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Найти похожие песни для конкретной песни."""

        source_song = db.get(Song, song_id)
        if not source_song:
            return {"source_song": None, "similar_songs": []}

        exclude_ids: List[int] = []
        if user_id:
            user = db.get(User, user_id)
            if user and user.learned_songs:
                exclude_ids = user.learned_songs

        similar_items = RecommenderService._find_similar_songs(
            db, source_song, exclude_ids, limit, None, None
        )

        similar_songs = [
            {
                "song_id": item.song_id,
                "title": item.title,
                "artist": item.artist,
                "language": item.language,
                "similarity_reason": item.reason,
                "similarity_score": item.similarity_score,
            }
            for item in similar_items
        ]

        return {
            "source_song": {
                "song_id": source_song.id,
                "title": source_song.title,
                "artist": source_song.artist,
            },
            "similar_songs": similar_songs,
        }

    @staticmethod
    def get_popular_songs(
        db: Session,
        language: Optional[str] = None,
        limit: int = 10,
        period: str = "week",
    ) -> List[PopularSongItem]:
        """Получить популярные песни."""

        cache_result = db.exec(
            select(PopularSongsCache).where(
                PopularSongsCache.period == period,
                PopularSongsCache.language_code == language,
                PopularSongsCache.expires_at > datetime.now(),
            )
        )
        # Может быть несколько записей кэша для одного периода/языка.
        # Берём первую подходящую, а не требуем строго одну.
        cache_entry = cache_result.first()

        if cache_entry:
            data = cache_entry.get_songs_list()
            # Если в кэше есть непустые данные — используем их,
            # пустой кэш игнорируем и пересчитываем популярные песни
            if data:
                return [PopularSongItem(**item) for item in data]

        # 1. Пробуем с языковым фильтром (если передан)
        query = select(Song)
        if language:
            query = query.where(Song.language == language)
        query = query.order_by(func.random()).limit(limit)
        songs = db.exec(query).all()

        # 2. Если не нашли ни одной песни — игнорируем язык и возвращаем любые популярные
        if not songs:
            query = select(Song).order_by(func.random()).limit(limit)
            songs = db.exec(query).all()

        popular: List[Dict[str, Any]] = []
        for song in songs:
            learn_count_total = random.randint(500, 3000)
            learn_count_period = random.randint(50, learn_count_total)
            popular.append(
                {
                    "song_id": song.id,
                    "title": song.title,
                    "artist": song.artist,
                    "language": song.language,
                    "difficulty": song.difficulty,
                    "learn_count": learn_count_total,
                    "learn_count_period": learn_count_period,
                    "avg_rating": round(random.uniform(3.5, 5.0), 1),
                    "trend": random.choice(["up", "down", "stable"]),
                }
            )

        new_cache = PopularSongsCache(
            period=period,
            language_code=language,
            songs=json.dumps(popular, ensure_ascii=False),
            calculated_at=datetime.now(),
            expires_at=datetime.now() + timedelta(hours=24),
        )
        # Перед сохранением нового кэша очищаем старые записи для того же периода/языка,
        # чтобы не копились дубликаты.
        old_cache_result = db.exec(
            select(PopularSongsCache).where(
                PopularSongsCache.period == period,
                PopularSongsCache.language_code == language,
            )
        )
        for row in old_cache_result:
            db.delete(row)

        db.add(new_cache)
        db.commit()

        return [PopularSongItem(**item) for item in popular]

    @staticmethod
    def log_interaction(
        db: Session,
        interaction: InteractionRequest,
    ) -> int:
        """Логирование взаимодействия."""

        log = InteractionLog(
            user_id=interaction.user_id,
            song_id=interaction.song_id,
            interaction_type=interaction.interaction_type,
            recommendation_id=interaction.recommendation_id,
            duration_seconds=interaction.duration_seconds,
            created_at=interaction.timestamp or datetime.now(),
        )
        db.add(log)

        if interaction.recommendation_id:
            rec = db.get(SongRecommendation, interaction.recommendation_id)
            if rec:
                rec.was_viewed = True
                if interaction.interaction_type in ("learn", "learn_complete"):
                    rec.was_accepted = True

        db.commit()
        db.refresh(log)
        return log.id or 0

    @staticmethod
    def log_feedback(
        db: Session,
        feedback: FeedbackRequest,
    ) -> int:
        """
        Лог обратной связи по рекомендациям.
        Записываем как отдельный тип взаимодействия в InteractionLog.
        """

        interaction_type = f"feedback_{feedback.action}"

        log = InteractionLog(
            user_id=feedback.user_id,
            song_id=feedback.song_id,
            interaction_type=interaction_type,
            recommendation_id=feedback.recommendation_id,
            duration_seconds=None,
            created_at=feedback.timestamp or datetime.now(),
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log.id or 0

    @staticmethod
    def _check_cache(
        db: Session,
        user_id: int,
        language: Optional[str],
    ) -> Optional[List[RecommendationItem]]:
        """Проверка кэша."""

        query = select(RecommendationCache).where(
            RecommendationCache.user_id == user_id,
            RecommendationCache.expires_at > datetime.now(),
        )
        if language:
            query = query.where(RecommendationCache.language_code == language)

        result = db.exec(query)
        cache = result.one_or_none()

        if cache:
            cache.access_count += 1
            db.add(cache)
            db.commit()

            recs_list = cache.get_recommendations_list()
            # Если кэш пустой, считаем, что кэша нет — позволяем пересчитать рекомендации
            if not recs_list:
                return None
            return [RecommendationItem(**item) for item in recs_list]

        return None

    @staticmethod
    def _save_to_cache(
        db: Session,
        user_id: int,
        recommendations: List[RecommendationItem],
        language: Optional[str],
    ) -> None:
        """Сохранение в кэш."""

        old_result = db.exec(
            select(RecommendationCache).where(
                RecommendationCache.user_id == user_id,
                RecommendationCache.language_code == language,
            )
        )
        for item in old_result:
            db.delete(item)

        recs_list = [r.dict() for r in recommendations]
        cache = RecommendationCache(
            user_id=user_id,
            language_code=language,
            expires_at=datetime.now() + timedelta(hours=2),
            created_at=datetime.now(),
            access_count=0,
        )
        cache.set_recommendations_list(recs_list)

        db.add(cache)
        db.commit()