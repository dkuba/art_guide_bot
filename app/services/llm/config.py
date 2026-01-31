#app\services\llm\config.py
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

@dataclass
class OpenAIConfig:
    api_key: str | None = os.getenv("OPENAI_API_KEY")
    temperature: float = float(os.getenv("OPENAI_MODEL_TEMPERATURE", 0.0))
    model: str = os.getenv("OPENAI_MODEL", "gpt-5")
