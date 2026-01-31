#app/services/llm/schemas.py
# schemas.py
from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import (BaseModel, Field, ValidationError, confloat,
                      field_validator)

# ── СТАРЫЕ (оставляем для обратной совместимости) ─────────────────────────────

class AuthorPayload(BaseModel):
    name: Optional[str] = None
    normalized: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)

class PaintingPayload(BaseModel):
    title: Optional[str] = None
    normalized: Optional[str] = None

class ParsedAuthorAndAndArtworkPayload(BaseModel):
    language: str = Field(..., min_length=2, max_length=10)  # ISO 639-1/2/… (на всякий случай до 10)
    author: AuthorPayload
    painting: PaintingPayload
    description: Optional[str] = None
    parser_confidence: confloat(ge=0.0, le=1.0)
    field_confidence: Dict[str, confloat(ge=0.0, le=1.0)] = Field(default_factory=dict)
    notes: Optional[str] = None

    @field_validator("language")
    @classmethod
    def normalize_lang(cls, v: str) -> str:
        return v.lower().strip()

    @field_validator("field_confidence")
    @classmethod
    def check_keys(cls, v: Dict[str, float]) -> Dict[str, float]:
        # advisory
        return v

# ── НОВЫЕ: мультиязычный пакет имён/названий ─────────────────────────────────

class LocalizedNames(BaseModel):
    ru: Optional[str] = None
    en: Optional[str] = None
    fr: Optional[str] = None
    de: Optional[str] = None
    romanized: Optional[str] = None  # для имён авторов при необходимости

class ParsedAuthorPaintingMulti(BaseModel):
    language: str = Field(..., min_length=2, max_length=10)
    author: Dict[str, object] = Field(...)   # {"names": LocalizedNames, "aliases": list[str]}
    painting: Dict[str, object] = Field(...) # {"titles": LocalizedNames}
    parser_confidence: confloat(ge=0.0, le=1.0)
    field_confidence: Dict[str, confloat(ge=0.0, le=1.0)] = Field(default_factory=dict)
    notes: Optional[str] = None

    @field_validator("language")
    @classmethod
    def normalize_lang(cls, v: str) -> str:
        return v.lower().strip()

    # Удобные аксессоры
    def author_names(self) -> LocalizedNames:
        data = self.author.get("names") or {}
        return LocalizedNames(**data)

    def painting_titles(self) -> LocalizedNames:
        data = self.painting.get("titles") or {}
        return LocalizedNames(**data)
