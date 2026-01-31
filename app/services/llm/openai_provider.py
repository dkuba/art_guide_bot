#app/services/llm/openai_provider.py
from __future__ import annotations

import json
import logging
from typing import Optional, Tuple

from pydantic import ValidationError
from tenacity import (retry, retry_if_exception_type, stop_after_attempt,
                      wait_exponential)

from .prompts import get_parser_prompt, get_parser_prompt_multilang
from .schemas import (ParsedAuthorAndAndArtworkPayload,
                      ParsedAuthorPaintingMulti)
from ...utils.text import strip_links

try:
    from openai import AsyncOpenAI  # type: ignore
except Exception as _e:  # pragma: no cover
    AsyncOpenAI = None

from .base import LLMProvider
from .config import OpenAIConfig
from .errors import LLMError

# 🔹 Схема для "обычного" структурированного парсинга
STRUCTURED_PARSE_SCHEMA = {
    "type": "object",
    "properties": {
        "language": {"type": "string", "minLength": 2, "maxLength": 10},
        "author": {
            "type": "object",
            "properties": {
                "name": {"type": ["string", "null"]},
                "normalized": {"type": ["string", "null"]},
                "aliases": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["name", "normalized", "aliases"],
            "additionalProperties": False
        },
        "painting": {
            "type": "object",
            "properties": {
                "title": {"type": ["string", "null"]},
                "normalized": {"type": ["string", "null"]}
            },
            "required": ["title", "normalized"],
            "additionalProperties": False
        },
        "description": {"type": ["string", "null"]},
        "parser_confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "field_confidence": {
            "type": "object",
            "properties": {
                "language": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "author.name": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "painting.title": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "description": {"type": "number", "minimum": 0.0, "maximum": 1.0}
            },
            "required": ["language", "author.name", "painting.title", "description"],
            "additionalProperties": False
        },
        "notes": {"type": ["string", "null"]}
    },
    "required": [
        "language", "author", "painting",
        "description", "parser_confidence",
        "field_confidence", "notes"
    ],
    "additionalProperties": False
}

# 🔹 Новая схема: мультиязычные имена/названия RU/EN/FR/DE (+ romanized)
STRUCTURED_PARSE_SCHEMA_MULTI = {
    "type":"object",
    "properties":{
        "language":{"type":"string","minLength":2,"maxLength":10},
        "author":{
            "type":"object",
            "properties":{
                "names":{
                    "type":"object",
                    "properties":{
                        "ru":{"type":["string","null"]},
                        "en":{"type":["string","null"]},
                        "fr":{"type":["string","null"]},
                        "de":{"type":["string","null"]},
                        "romanized":{"type":["string","null"]}
                    },
                    "required":["ru","en","fr","de","romanized"],
                    "additionalProperties":False
                },
                "aliases":{"type":"array","items":{"type":"string"}}
            },
            "required":["names","aliases"],
            "additionalProperties":False
        },
        "painting":{
            "type":"object",
            "properties":{
                "titles":{
                    "type":"object",
                    "properties":{
                        "ru":{"type":["string","null"]},
                        "en":{"type":["string","null"]},
                        "fr":{"type":["string","null"]},
                        "de":{"type":["string","null"]}
                    },
                    "required":["ru","en","fr","de"],
                    "additionalProperties":False
                }
            },
            "required":["titles"],
            "additionalProperties":False
        },
        "parser_confidence":{"type":"number","minimum":0.0,"maximum":1.0},
        "field_confidence":{
            "type":"object",
            "properties":{
                "language":{"type":"number","minimum":0.0,"maximum":1.0},
                "author":{"type":"number","minimum":0.0,"maximum":1.0},
                "painting":{"type":"number","minimum":0.0,"maximum":1.0}
            },
            "required":["language","author","painting"],
            "additionalProperties":False
        },
        "notes":{"type":["string","null"]}
    },
    "required":["language","author","painting","parser_confidence","field_confidence","notes"],
    "additionalProperties":False
}

try:
    import langid
    _HAS_LANGID = True
except Exception:
    _HAS_LANGID = False

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class OpenAIProvider(LLMProvider):
    def __init__(self, cfg: OpenAIConfig | None = None):
        if AsyncOpenAI is None:
            raise LLMError("openai package is not installed. Run: pip install openai")
        self.cfg = cfg or OpenAIConfig()
        if not self.cfg.api_key:
            raise LLMError("Set OPENAI_API_KEY env var for OpenAI provider")
        self.client = AsyncOpenAI(api_key=self.cfg.api_key)
        self.model = self.cfg.model

    @retry(
        wait=wait_exponential(multiplier=0.5, min=1, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def generate(self, prompt: str) -> str:
        """
        Генерация текста. Путь 1: Responses API.
        Путь 2 (фолбэк): chat.completions без response_format.
        """
        # 1) Responses API
        try:
            resp = await self.client.responses.create(model=self.model,
                                                      tools=[{"type": "web_search"}],
                                                      input=prompt)
            text = getattr(resp, "output_text", None) or _extract_openai_text(resp)
            if not text:
                raise LLMError("Empty response from OpenAI")
            logger.info(f'llm response text: {prompt}')
            return strip_links(text.strip())
        except TypeError:
            logger.warning('using OpenAI SDK → chat.completions due to typeerror in self.client.responses.create')
            # 2) Старый/несовместимый SDK → chat.completions

            comp = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an art expert."},
                    {"role": "user", "content": prompt},
                ],
                temperature=self.cfg.temperature,
            )
            text = getattr(comp.choices[0].message, "content", "") or ""
            if not text:
                raise LLMError("Empty response from OpenAI (fallback)")
            return strip_links(text.strip())
        except Exception as e:
            raise LLMError(f"OpenAI error: {e}")

    def _detect_lang_locally(self, text: str) -> Optional[str]:
        if not _HAS_LANGID:
            return None
        lang, _ = langid.classify(text)
        return lang

    def _adjust_confidence(self, parsed: ParsedAuthorAndAndArtworkPayload, raw_query: str) -> float:
        conf = float(parsed.parser_confidence)
        lang_llm = parsed.language
        lang_local = self._detect_lang_locally(raw_query)
        if lang_local and lang_local != lang_llm:
            conf *= 0.80
        if not parsed.author.name or not parsed.painting.title:
            conf *= 0.60
        return conf

    async def _call_llm_parse(self, raw_query: str, prompt: str) -> ParsedAuthorAndAndArtworkPayload:
        """
        Возвращает ParsedAuthorAndAndArtworkPayload, используя:
          1) Responses + JSON Schema (strict), если доступно,
          2) Fallback: chat.completions в JSON mode.
        """
        try:
            # (1) Современный путь: Responses c JSON Schema
            try:
                resp = await self.client.responses.create(
                    model=self.model,
                    input=[
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": raw_query},
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "ParsedAuthorAndArtworkPayload",
                            "schema": STRUCTURED_PARSE_SCHEMA,
                            "strict": True
                        }
                    },
                    temperature=self.cfg.temperature,
                )
                data = getattr(resp, "output_parsed", None)
                if data is None:
                    text = getattr(resp, "output_text", "") or ""
                    data = json.loads(text) if text.strip() else None
                if not isinstance(data, dict):
                    raise LLMError("Empty or non-dict structured output")
                return ParsedAuthorAndAndArtworkPayload.model_validate(data)
            except TypeError:
                # (2) Старый SDK: JSON mode у chat.completions
                comp = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": raw_query},
                    ],
                    response_format={"type": "json_object"},
                    temperature=self.cfg.temperature,
                )
                text = getattr(comp.choices[0].message, "content", "") or ""
                data = json.loads(text)
                return ParsedAuthorAndAndArtworkPayload.model_validate(data)
        except Exception as e:
            raise LLMError(f"LLM parse failed: {e}")

    async def parse_user_query(self, raw_query: str) -> Tuple[Optional[ParsedAuthorAndAndArtworkPayload], float, Optional[str]]:
        try:
            parsed: ParsedAuthorAndAndArtworkPayload = await self._call_llm_parse(raw_query, get_parser_prompt())
            final_conf = self._adjust_confidence(parsed, raw_query)
            return parsed, final_conf, None
        except ValidationError as e:
            return None, 0.0, f"validation_error: {e.errors()}"
        except Exception as e:
            return None, 0.0, f"llm_error: {str(e)}"

    # ── НОВЫЙ метод: мультиязычный парсер ─────────────────────────────────────
    async def parse_user_query_multi(self, raw_query: str) -> tuple[ParsedAuthorPaintingMulti | None, float, str | None]:
        """
        Возвращает: (ParsedAuthorPaintingMulti | None, confidence, error | None)
        """
        try:
            # (1) Responses + JSON Schema
            try:
                resp = await self.client.responses.create(
                    model=self.model,
                    input=[
                        {"role": "system", "content": get_parser_prompt_multilang()},
                        {"role": "user", "content": raw_query},
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "ParsedAuthorPaintingMulti",
                            "schema": STRUCTURED_PARSE_SCHEMA_MULTI,
                            "strict": True,
                        }
                    },
                    temperature=self.cfg.temperature,
                )
                data = getattr(resp, "output_parsed", None)
                if data is None:
                    text = getattr(resp, "output_text", "") or ""
                    data = json.loads(text) if text.strip() else None
                if not isinstance(data, dict):
                    raise LLMError("Empty structured output")
            except TypeError:
                # (2) Fallback на chat.completions JSON mode
                comp = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": get_parser_prompt_multilang()},
                        {"role": "user", "content": raw_query},
                    ],
                    response_format={"type": "json_object"},
                    temperature=self.cfg.temperature,
                )
                text = getattr(comp.choices[0].message, "content", "") or ""
                data = json.loads(text)

            parsed = ParsedAuthorPaintingMulti.model_validate(data)
            return parsed, float(parsed.parser_confidence), None
        except Exception as e:
            return None, 0.0, f"llm_error: {e}"


def _extract_openai_text(resp) -> str:
    try:
        if hasattr(resp, "output") and resp.output and hasattr(resp.output[0], "content"):
            parts = resp.output[0].content
            texts = [p.text for p in parts if getattr(p, "type", "") == "output_text" or hasattr(p, "text")]
            return "\n".join([t.value if hasattr(t, "value") else t for t in texts])
    except Exception:
        pass
    try:
        data = json.loads(resp.model_dump_json())
        choices = data.get("choices") or []
        if choices:
            return choices[0].get("message", {}).get("content", "")
    except Exception:
        return ""
    return ""
