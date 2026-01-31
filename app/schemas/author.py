#app\schemas\author.py
"""
Pydantic-схемы для работы с автором и его переводами.
"""

from pydantic import BaseModel, Field, constr


class AuthorTranslationBase(BaseModel):
    language: constr(min_length=2, max_length=5)
    name: str = Field(..., max_length=128)


class AuthorTranslationCreate(AuthorTranslationBase):
    pass


class AuthorTranslationRead(AuthorTranslationBase):
    id: int
    author_id: int

    class Config:
        from_attributes=True


class AuthorCreate(BaseModel):
    translation: AuthorTranslationCreate


class AuthorRead(BaseModel):
    id: int
    translations: list[AuthorTranslationRead]

    class Config:
        from_attributes = True
