# tests/test_integration.py
import pytest
from sqlalchemy import select

from app.models.audio import Audio
from app.models.author import Author
from app.models.author_translation import AuthorTranslation
from app.models.painting import Painting
from app.models.painting_translation import PaintingTranslation
from app.tasks.generate_description import generate_description_and_audio


@pytest.mark.asyncio
async def test_create_and_generate_painting_translation(db, monkeypatch):
    # Мокаем внешние async-сервисы, чтобы тест был оффлайн и быстрым
    import app.tasks.generate_description as gd

    async def fake_desc(title, author, lang):
        return "fake description"

    async def fake_tts(text, lang):
        return b"FAKE_OGG"

    async def fake_upload(data, key):
        return None

    monkeypatch.setattr(gd, "generate_description_async", fake_desc)
    monkeypatch.setattr(gd, "synthesize_speech_async", fake_tts)
    monkeypatch.setattr(gd, "upload_to_s3_async", fake_upload)

    # 1. Создаём автора и переводы
    async with db.begin():
        author = Author()
        db.add(author)
        await db.flush()
        author_id = author.id
        db.add(AuthorTranslation(author_id=author_id, language="en", name="Leonardo da Vinci"))
        db.add(AuthorTranslation(author_id=author_id, language="ru", name="Леонардо да Винчи"))

    # 2. Создаём картину и перевод
    async with db.begin():
        painting = Painting(author_id=author_id)
        db.add(painting)
        await db.flush()
        painting_id = painting.id
        db.add(PaintingTranslation(
            painting_id=painting_id,
            language="en",
            title="Test Painting",
            description="A test description"
        ))

    # 3. Генерируем перевод и озвучку на русском (Celery eager выполнит синхронно)
    generate_description_and_audio.delay(painting_id, "ru")

    # 4. Проверяем, что появился перевод на русском
    result = await db.execute(
        select(PaintingTranslation).where(
            PaintingTranslation.painting_id == painting_id,
            PaintingTranslation.language == "ru"
        )
    )
    translation = result.scalars().first()
    assert translation is not None
    assert translation.language == "ru"
    assert translation.title  # Должно быть не пусто

    # 5. Проверяем, что появился аудиофайл
    result = await db.execute(
        select(Audio).where(
            Audio.painting_id == painting_id,
            Audio.language == "ru"
        )
    )
    audio = result.scalars().first()
    assert audio is not None
    assert audio.s3_path  # Проверяем, что путь есть
