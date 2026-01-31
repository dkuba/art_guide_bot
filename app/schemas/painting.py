#app/schemas/painting.py
"""
Pydantic-схемы для работы с моделью Painting и её переводами.
"""

from pydantic import BaseModel, Field, constr


class PaintingTranslationBase(BaseModel):
    language: constr(min_length=2, max_length=5)  # например: 'ru', 'en', 'fr'
    title: str = Field(..., max_length=256)
    # 🔸 делаем описание необязательным: создаём title-переводы, описание генерим по запросу языка
    description: str | None = None


class PaintingTranslationCreate(PaintingTranslationBase):
    pass


class PaintingTranslationRead(PaintingTranslationBase):
    id: int
    painting_id: int

    class Config:
        from_attributes = True


class PaintingCreate(BaseModel):
    author_id: int | None = None
    translation: PaintingTranslationCreate


class PaintingRead(BaseModel):
    id: int
    author_id: int | None
    translations: list[PaintingTranslationRead]

    class Config:
        from_attributes = True
