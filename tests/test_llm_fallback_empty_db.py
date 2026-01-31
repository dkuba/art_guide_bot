# tests/test_llm_fallback_empty_db.py
import types
import sys
import pytest

"""
Тест имитирует пустую БД и подменяет модуль app.services.llm.openai_provider,
чтобы _llm_linking_or_text получил "ответ LLM" на ВЕСЬ исходный запрос.
Ожидание: find_painting_and_author_any_lang вернёт None для id,
но вернёт корректные текстовые подсказки title/author из LLM.
"""

# ---- Подмена OpenAIProvider, чтобы не трогать реальный SDK/ключи ----

class _DummyLocalized:
    def __init__(self, data: dict):
        self._data = data
    def model_dump(self):
        return dict(self._data)

class _DummyParsedMulti:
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
    # для совместимости
    parser_confidence = 0.95
    language = "ru"

class _FakeOpenAIProvider:
    async def parse_user_query_multi(self, raw_query: str):
        # убеждаемся, что в провайдер приходит вся строка пользователя
        assert isinstance(raw_query, str)
        assert "мона" in raw_query.lower() and "давинчи" in raw_query.lower()
        return _DummyParsedMulti(), 0.95, None

# Инжектим фейковый модуль так, чтобы "from app.services.llm.openai_provider import OpenAIProvider"
# внутри app.services.parse_painting подтянул наш класс.
_fake_module = types.ModuleType("app.services.llm.openai_provider")
setattr(_fake_module, "OpenAIProvider", _FakeOpenAIProvider)
sys.modules["app.services.llm.openai_provider"] = _fake_module


# ---- Фейковая async-сессия с пустыми результатами ----

class _ResultScalarsEmpty:
    def all(self): return []
    def first(self): return None

class _ResultEmpty:
    def scalars(self): return _ResultScalarsEmpty()

class _FakeAsyncSession:
    async def execute(self, *args, **kwargs):
        # Всегда "пустая БД"
        return _ResultEmpty()


@pytest.mark.asyncio
async def test_llm_fallback_uses_full_input_when_db_is_empty():
    from app.services.parse_painting import find_painting_and_author_any_lang

    db = _FakeAsyncSession()
    text = "Мона лиза давинчи"

    pid, aid, title, author = await find_painting_and_author_any_lang(
        db,
        text,
        use_llm=True,
        min_conf=0.5,
    )

    # В пустой БД id'шников нет…
    assert pid is None and aid is None

    # …но LLM вернул корректные разобранные названия из исходной строки ЦЕЛИКОМ
    assert title == "Мона Лиза"
    assert author == "Леонардо да Винчи"
