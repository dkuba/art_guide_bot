#app\services\llm\description.py
from __future__ import annotations

from app.services.llm import LLMProvider, get_llm_provider
from app.services.llm.prompts import get_description_prompt, get_final_description_prompt


async def get_artwork_description(title: str, author_name: str, language: str, *, provider: LLMProvider | None = None) -> str:
    prov = provider or get_llm_provider()
    prompt = get_description_prompt(title, author_name, language)
    return await prov.generate(prompt)


async def get_final_artwork_description(title: str,
                                        author_name: str,
                                        language: str,
                                        description: str,
                                        *,
                                        provider: LLMProvider | None = None) -> str:
    prov = provider or get_llm_provider()
    prompt = get_final_description_prompt(title, author_name, language, description)
    return await prov.generate(prompt)
