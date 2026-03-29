"""
Скрипт для добавления тестовых пользователей с изученными песнями.
Нужно для демонстрации ассоциативных правил Apriori.
"""

from sqlmodel import Session, select
from database.connection import engine
from models.users import User

def add_test_users():
    """Добавляет пользователей с разными наборами изученных песен."""
    
    with Session(engine) as session:
        # Тестовые пользователи с разными паттернами обучения
        test_users = [
            User(email=f"test_user_{i}@linguatune.com", password="test123", 
                 learned_songs=songs, username=f"test_user_{i}")
            for i, songs in enumerate([
                [1, 2, 5],      # Пользователь 1: Английские Beatles + Imagine Dragons
                [1, 2, 7],      # Пользователь 2: Английские + Итальянская
                [1, 5, 8],      # Пользователь 3: Английские + Корейская
                [2, 5, 7],      # Пользователь 4: Похожий паттерн
                [1, 2, 5, 7],   # Пользователь 5: Много песен
                [4, 6, 10],     # Пользователь 6: Испанские + Немецкие + Русские
                [4, 6, 9],      # Пользователь 7: Похожий паттерн
                [4, 10, 11],    # Пользователь 8: Испанские + Русские + Английские
                [1, 4, 7],      # Пользователь 9: Разноязычные
                [2, 5, 11],     # Пользователь 10: Разноязычные
            ], start=9)
        ]
        
        print(f"📝 Добавление {len(test_users)} тестовых пользователей...")
        
        for user in test_users:
            session.add(user)
            print(f"   Добавлен: {user.email} с песнями {user.learned_songs}")
        
        session.commit()
        
        # Показываем статистику
        all_users = session.exec(select(User)).all()
        users_with_songs = [u for u in all_users if u.learned_songs]
        
        print(f"\n✅ Готово!")
        print(f"   Всего пользователей: {len(all_users)}")
        print(f"   С изученными песнями: {len(users_with_songs)}")
        
        # Показываем какие песни чаще всего изучаются
        song_counts = {}
        for user in users_with_songs:
            for song_id in user.learned_songs:
                song_counts[song_id] = song_counts.get(song_id, 0) + 1
        
        print(f"\n📊 Популярные песни:")
        for song_id, count in sorted(song_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
            print(f"   Песня {song_id}: {count} раз")

if __name__ == "__main__":
    add_test_users()
