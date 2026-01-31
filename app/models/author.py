#app\models\author.py
"""
Модель автора (без имени — имя хранится отдельно в author_translations).
"""

from __future__ import annotations

from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Author(Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    paintings: Mapped[list["Painting"]] = relationship("Painting", back_populates="author")
    translations: Mapped[list["AuthorTranslation"]] = relationship("AuthorTranslation", back_populates="author", cascade="all, delete-orphan")
