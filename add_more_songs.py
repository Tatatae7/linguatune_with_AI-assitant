"""
Скрипт для очистки и добавления песен в базу данных.
"""

from sqlmodel import Session, select
from database.connection import engine, create_db_and_tables
from models.songs import Song

def cleanup_and_add_songs():
    """Удалить string записи и добавить новые песни."""
    
    create_db_and_tables()
    
    with Session(engine) as session:
        # Удаляем записи со "string"
        print("🗑️ Удаление записей со 'string'...")
        songs = session.exec(select(Song)).all()
        for song in songs:
            if song.title == "string" or song.artist == "string" or song.language == "string":
                print(f"   Удаляем: {song.title} - {song.artist}")
                session.delete(song)
        session.commit()
        print("✅ Очистка завершена")
        
        # Новые песни для добавления
        new_songs = [
            # Английский
            Song(
                title="Hello",
                artist="Adele",
                language="Английский",
                lyrics_original="Hello, it's me...",
                lyrics_translation="Привет, это я...",
                difficulty="intermediate",
                vocabulary=["hello", "me", "thousand", "sorry"],
                duration=295,
                genre="Pop",
                year=2015
            ),
            Song(
                title="Someone Like You",
                artist="Adele",
                language="Английский",
                lyrics_original="I heard that you're settled down...",
                lyrics_translation="Я слышал, что ты успокоился...",
                difficulty="intermediate",
                vocabulary=["heard", "settled", "dream", "wish"],
                duration=285,
                genre="Pop",
                year=2011
            ),
            Song(
                title="Perfect",
                artist="Ed Sheeran",
                language="Английский",
                lyrics_original="I found a love for me...",
                lyrics_translation="Я нашёл любовь для себя...",
                difficulty="beginner",
                vocabulary=["found", "love", "perfect", "dance"],
                duration=263,
                genre="Pop",
                year=2017
            ),
            Song(
                title="Shape of You",
                artist="Ed Sheeran",
                language="Английский",
                lyrics_original="The club isn't the best place to find a lover...",
                lyrics_translation="Клуб не лучшее место чтобы найти любимого...",
                difficulty="intermediate",
                vocabulary=["club", "lover", "bar", "kitchen"],
                duration=234,
                genre="Pop",
                year=2017
            ),
            Song(
                title="Believer",
                artist="Imagine Dragons",
                language="Английский",
                lyrics_original="First things first...",
                lyrics_translation="Перво-наперво...",
                difficulty="intermediate",
                vocabulary=["believer", "pain", "break", "build"],
                duration=204,
                genre="Rock",
                year=2017
            ),
            # Испанский
            Song(
                title="La Bamba",
                artist="Ritchie Valens",
                language="Испанский",
                lyrics_original="Para bailar la bamba...",
                lyrics_translation="Чтобы танцевать ламбаду...",
                difficulty="beginner",
                vocabulary=["bailar", "bamba", "cima", "cima"],
                duration=122,
                genre="Folk",
                year=1958
            ),
            Song(
                title="Bésame Mucho",
                artist="Consuelo Velázquez",
                language="Испанский",
                lyrics_original="Bésame, bésame mucho...",
                lyrics_translation="Целуй меня, целуй крепко...",
                difficulty="intermediate",
                vocabulary=["bésame", "mucho", "miedo", "tenerte"],
                duration=180,
                genre="Bolero",
                year=1940
            ),
            # Французский
            Song(
                title="La Vie en Rose",
                artist="Édith Piaf",
                language="Французский",
                lyrics_original="Des yeux qui font baisser les miens...",
                lyrics_translation="Глаза, которые заставляют опустить мои...",
                difficulty="intermediate",
                vocabulary=["yeux", "rose", "coeur", "amour"],
                duration=207,
                genre="Chanson",
                year=1947
            ),
            Song(
                title="Alors on danse",
                artist="Stromae",
                language="Французский",
                lyrics_original="Qui dit études dit travail...",
                lyrics_translation="Кто говорит учёба, говорит работа...",
                difficulty="intermediate",
                vocabulary=["études", "travail", "danse", "soir"],
                duration=212,
                genre="Electronic",
                year=2009
            ),
            # Немецкий
            Song(
                title="99 Luftballons",
                artist="Nena",
                language="Немецкий",
                lyrics_original="Hast du etwas Zeit für mich...",
                lyrics_translation="У тебя есть время для меня...",
                difficulty="intermediate",
                vocabulary=["luftballons", "krieg", "stern", "flieger"],
                duration=231,
                genre="New Wave",
                year=1983
            ),
            Song(
                title="Atemlos durch die Nacht",
                artist="Helene Fischer",
                language="Немецкий",
                lyrics_original="Ich hab' geträumt von dir...",
                lyrics_translation="Я мечтала о тебе...",
                difficulty="intermediate",
                vocabulary=["atemlos", "nacht", "geträumt", "liebe"],
                duration=222,
                genre="Schlager",
                year=2013
            ),
            # Итальянский
            Song(
                title="Nel blu dipinto di blu",
                artist="Domenico Modugno",
                language="Итальянский",
                lyrics_original="Penso che un sogno così...",
                lyrics_translation="Думаю, что такой сон...",
                difficulty="intermediate",
                vocabulary=["sogno", "blu", "volo", "cielo"],
                duration=210,
                genre="Pop",
                year=1958
            ),
            # Корейский
            Song(
                title="Gangnam Style",
                artist="PSY",
                language="Корейский",
                lyrics_original="Oppan Gangnam style...",
                lyrics_translation="Оппа гангнам стайл...",
                difficulty="beginner",
                vocabulary=["oppa", "gangnam", "style", "girl"],
                duration=219,
                genre="K-Pop",
                year=2012
            ),
            Song(
                title="Boy With Luv",
                artist="BTS",
                language="Корейский",
                lyrics_original="Oh my my my...",
                lyrics_translation="О май май май...",
                difficulty="intermediate",
                vocabulary=["boy", "luv", "dream", "heart"],
                duration=230,
                genre="K-Pop",
                year=2019
            ),
            # Японский
            Song(
                title="Sukiyaki",
                artist="Kyu Sakamoto",
                language="Японский",
                lyrics_original="Ue o muite arukou...",
                lyrics_translation="Пойду, глядя вверх...",
                difficulty="beginner",
                vocabulary=["sukiyaki", "namida", "kokoro", "hoshi"],
                duration=153,
                genre="Pop",
                year=1961
            ),
            # Русский
            Song(
                title="Калинка",
                artist="Народная",
                language="Русский",
                lyrics_original="Калинка, калинка, калинка моя...",
                lyrics_translation="",
                difficulty="beginner",
                vocabulary=["калинка", "малинка", "девушка", "красавица"],
                duration=180,
                genre="Folk",
                year=1860
            ),
            Song(
                title="Московские окна",
                artist="Татьяна Буланова",
                language="Русский",
                lyrics_original="Московские окна, московские ночи...",
                lyrics_translation="",
                difficulty="intermediate",
                vocabulary=["окна", "ночи", "встреча", "любовь"],
                duration=240,
                genre="Pop",
                year=1994
            ),
        ]
        
        # Добавляем песни
        print(f"\n🎵 Добавление {len(new_songs)} новых песен...")
        for song in new_songs:
            session.add(song)
            print(f"   Добавлено: {song.title} - {song.artist} ({song.language})")
        
        session.commit()
        print(f"\n✅ Готово! Добавлено {len(new_songs)} песен")
        
        # Показываем итоговую статистику
        all_songs = session.exec(select(Song)).all()
        print(f"\n📊 Всего песен в базе: {len(all_songs)}")
        
        # По языкам
        by_language = {}
        for song in all_songs:
            by_language[song.language] = by_language.get(song.language, 0) + 1
        
        print("\n📈 По языкам:")
        for lang, count in sorted(by_language.items()):
            print(f"   {lang}: {count}")

if __name__ == "__main__":
    cleanup_and_add_songs()
