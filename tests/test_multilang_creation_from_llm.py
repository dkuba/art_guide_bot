# tests/test_multilang_creation_from_llm.py
import sys
import types
import pytest
from sqlalchemy import select

from app.models.author_translation import AuthorTranslation
from app.models.painting_translation import PaintingTranslation
from app.models.audio import Audio, AudioType


# --------- Моки внешних сервисов и мультиязычного парсера ---------

class _DummyLocalized:
    def __init__(self, data: dict):
        self._data = data

    def model_dump(self):
        # Имитация pydantic LocalizedNames.model_dump()
        return dict(self._data)


class _DummyParsedMulti:
    # Имитация ParsedAuthorPaintingMulti с нужными методами
    def author_names(self):
        return _DummyLocalized({
            "ru": "Леонардо да Винчи",
            "en": "Leonardo da Vinci",
            "fr": "Léonard de Vinci",
            "de": "Leonardo da Vinci",
            "romanized": "Leonardo da Vinci",
        })

    def painting_titles(self):
        return _DummyLocalized({
            "ru": "Мона Лиза",
            "en": "Mona Lisa",
            "fr": "La Joconde",
            "de": "Mona Lisa",
        })


class _FakeOpenAIProvider:
    async def parse_user_query_multi(self, raw_query: str):
        # Очень важно: сюда должна прийти ВСЯ исходная строка пользователя
        assert isinstance(raw_query, str) and raw_query.strip()
        return _DummyParsedMulti(), 0.99, None


@pytest.mark.asyncio
async def test_llm_multilang_creation_when_ids_not_found(db, monkeypatch):
    """
    Сценарий:
      - В БД ничего нет (фикстура prepare_database создаёт пустую БД).
      - Пользователь просит "Мона лиза давинчи" на языке ru.
      - Парсер ID не нашёл → запускается generate_and_create_new_painting.
      - LLM (замокан) возвращает ru/en/fr/de.
      - В БД появляются переводы автора и картины на все языки.
      - Описание и озвучка — только на языке пользователя (ru).
    """

    # 1) Подменяем модуль с провайдером LLM, чтобы внутри задачи импорт подтянул наш класс
    fake_mod = types.ModuleType("app.services.llm.openai_provider")
    setattr(fake_mod, "OpenAIProvider", _FakeOpenAIProvider)
    sys.modules["app.services.llm.openai_provider"] = fake_mod

    # 2) Глушим сеть: описание/tts/s3
    import app.tasks.generate_description as gd

    async def fake_desc(title, author, lang):
        # Проверим, что описание генерится именно на языке пользователя
        assert lang == "ru"
        return "fake description ru"

    async def fake_tts(text, lang):
        assert lang == "ru"
        return b"FAKE_OGG"

    async def fake_upload(data, key):
        # имитируем успешную загрузку в S3
        return None

    monkeypatch.setattr(gd, "generate_description_async", fake_desc)
    monkeypatch.setattr(gd, "synthesize_speech_async", fake_tts)
    monkeypatch.setattr(gd, "upload_to_s3_async", fake_upload)

    # 3) Запускаем задачу полного цикла (Celery в тестах — eager)
    from app.tasks.generate_description import generate_and_create_new_painting
    generate_and_create_new_painting.delay(
        title="Мона Лиза", author_name="Леонардо да Винчи", language="ru", telegram_user_id=None
    )

    # 4) Проверяем, что в БД созданы переводы на все языки
    # Автор: 4 перевода имени (ru/en/fr/de)
    rows = (await db.execute(select(AuthorTranslation))).scalars().all()
    assert len(rows) >= 4, "Ожидались переводы автора на 4 языка"

    names_by_lang = {(r.language, r.name) for r in rows}
    assert ("ru", "Леонардо да Винчи") in names_by_lang
    assert ("en", "Leonardo da Vinci") in names_by_lang
    assert ("fr", "Léonard de Vinci") in names_by_lang
    assert ("de", "Leonardo da Vinci") in names_by_lang

    # Получим author_id для дальнейшей проверки
    author_id = next(r.author_id for r in rows if r.language == "ru")

    # Картина: 4 перевода названия (ru/en/fr/de) и описание — только на ru
    ptrs = (await db.execute(
        select(PaintingTranslation).where(PaintingTranslation.painting_id.isnot(None))
    )).scalars().all()
    assert len(ptrs) >= 4, "Ожидались переводы картины на 4 языка"

    titles = {(t.language, t.title) for t in ptrs}
    assert ("ru", "Мона Лиза") in titles
    assert ("en", "Mona Lisa") in titles
    assert ("fr", "La Joconde") in titles
    assert ("de", "Mona Lisa") in titles

    # Один painting_id для аудио/описаний
    painting_id = next(t.painting_id for t in ptrs if t.language == "ru")

    # Проверка описаний: ru — заполнено, остальные — None
    desc_by_lang = {t.language: t.description for t in ptrs if t.painting_id == painting_id}
    assert desc_by_lang.get("ru") == "fake description ru"
    assert desc_by_lang.get("en") in (None, "")  # описание не генерим
    assert desc_by_lang.get("fr") in (None, "")
    assert desc_by_lang.get("de") in (None, "")

    # 5) Аудио: только для ru
    audios = (await db.execute(
        select(Audio).where(Audio.painting_id == painting_id, Audio.type == AudioType.DESCRIPTION)
    )).scalars().all()
    langs = {a.language for a in audios}
    assert "ru" in langs, "Должно быть создано аудио на языке пользователя (ru)"
    assert not ({"en", "fr", "de"} & langs), "На других языках аудио создаваться не должно"
