"""
Скрипт для создания AI-таблиц в существующей базе данных.
Запускайте после обновления моделей.
"""

from sqlmodel import SQLModel, create_engine
from database.connection import engine
from models.ai_models import (
    UserAnalytics,
    LanguageStatistics,
    UserAchievement,
    VocabularyAnalysis,
    DailyActivity,
)

def create_ai_tables():
    """Создать AI-таблицы в базе данных."""
    print("🔄 Создание AI-таблиц...")
    
    # Сначала удалим старые таблицы если они существуют
    print("🗑️  Удаление старых таблиц...")
    SQLModel.metadata.drop_all(
        engine,
        tables=[
            UserAnalytics.__table__,
            LanguageStatistics.__table__,
            UserAchievement.__table__,
            VocabularyAnalysis.__table__,
            DailyActivity.__table__,
        ],
        checkfirst=True
    )
    
    # Создаём новые таблицы
    print("✨ Создание новых таблиц...")
    SQLModel.metadata.create_all(
        engine,
        tables=[
            UserAnalytics.__table__,
            LanguageStatistics.__table__,
            UserAchievement.__table__,
            VocabularyAnalysis.__table__,
            DailyActivity.__table__,
        ],
        checkfirst=True
    )
    
    print("✅ AI-таблицы успешно созданы!")
    print("\nСозданные таблицы:")
    print("  - user_analytics")
    print("  - language_statistics")
    print("  - user_achievements")
    print("  - vocabulary_analysis")
    print("  - daily_activity")

if __name__ == "__main__":
    create_ai_tables()
