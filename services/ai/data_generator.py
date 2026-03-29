# services/ai/data_generator.py
from sqlalchemy.orm import Session
from models import models
import random
from datetime import datetime, timedelta

def generate_test_data(db: Session):
    """Генерирует тестовые данные (Сценарий 5.1)"""
    # Здесь ваш код генерации (адаптированный под SQLAlchemy)
    # Пример:
    for i in range(2000):
        test_score = random.randint(0, 10)
        level = 'beginner' if test_score <= 3 else 'intermediate' if test_score <= 7 else 'advanced'
        user_level = models.UserLevel(
            user_id=random.randint(1, 100),
            language_code=random.choice(['en', 'es', 'fr']),
            level=level,
            test_score=test_score,
            last_test_date=datetime.now() - timedelta(days=random.randint(1, 365))
        )
        db.add(user_level)
    db.commit()
    return {"message": "2000 records generated"}