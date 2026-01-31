#app/services/llm/demo_parse_user_query.py
"""
Мини-скрипт для проверки метода OpenAIProvider.parse_user_query.

Запуск:
    export OPENAI_API_KEY=sk-...   # или задайте в .env
    python -m app.services.llm.demo_parse_user_query

Либо с кастомной строкой запроса:
    python -m app.services.llm.demo_parse_user_query "девятый вал айвазовский"

Требования:
    pip install openai python-dotenv
"""
from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from dotenv import load_dotenv

from app.services.llm.openai_provider import OpenAIProvider


def _pretty(obj: Any) -> str:
    try:
        # Поддержка pydantic-моделей
        from pydantic import BaseModel  # type: ignore
        if isinstance(obj, BaseModel):
            return json.dumps(obj.model_dump(), ensure_ascii=False, indent=2)
    except Exception:
        pass
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


async def main() -> None:
    load_dotenv()

    # Строка по умолчанию
    query = "Утро Кустодиев"
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:]).strip()

    try:
        provider = OpenAIProvider()
    except Exception as e:
        print(f"❌ Не удалось инициализировать OpenAIProvider: {e}")
        print("↪︎ Убедитесь, что установлен пакет 'openai' и задана переменная окружения OPENAI_API_KEY.")
        sys.exit(2)

    parsed, final_conf, err = await provider.parse_user_query_multi(query)

    print(f"🔎 Ввод: {query!r}")
    if err:
        print(f"⚠️ Ошибка парсинга: {err}")

    if parsed:
        print("\n✅ ParsedPayload:")
        print(_pretty(parsed))
        print(f"\n📊 Итоговая уверенность: {final_conf:.3f}")
    else:
        print("❌ parse_user_query вернул None (parsed).")


if __name__ == "__main__":
    asyncio.run(main())
