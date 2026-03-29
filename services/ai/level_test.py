# services/ai/level_test.py
from datetime import datetime

def determine_level(correct_answers: int) -> str:
    """Определяет уровень по количеству правильных ответов (Сценарий 5.4)"""
    if correct_answers <= 3:
        return 'beginner'
    elif correct_answers <= 7:
        return 'intermediate'
    else:
        return 'advanced'

def calculate_score(answers: list, correct_keys: list) -> int:
    """Подсчитывает количество правильных ответов"""
    score = 0
    for user_ans, correct_ans in zip(answers, correct_keys):
        if user_ans == correct_ans:
            score += 1
    return score

# Функция для сохранения результата в БД (понадобится работа с models/)
def save_test_result(db_session, user_id: int, score: int, level: str):
    """Сохраняет результат теста в таблицу placement_tests"""
    # Здесь будет код для добавления записи в БД
    # new_result = PlacementTest(user_id=user_id, correct_answers=score, determined_level=level)
    # db_session.add(new_result)
    # db_session.commit()
    pass