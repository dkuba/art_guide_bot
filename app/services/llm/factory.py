#app\services\llm\factory.py
from __future__ import annotations

import os

from .base import LLMProvider
from .errors import LLMError
from .openai_provider import OpenAIProvider


def get_llm_provider(provider: str | None = None) -> LLMProvider:
    name = (provider or os.getenv("LLM_PROVIDER", "openai")).lower()
    if name == "openai":
        return OpenAIProvider()
    raise LLMError(f"Unknown or unsupported provider: {name}")