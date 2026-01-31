#app\models\author_translation.py
"""
Модель перевода имени автора на разные языки.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.author import Author


class AuthorTranslation(Base):
    __tablename__ = "author_translations"
    __table_args__ = (
        UniqueConstraint("author_id", "language", name="uq_author_translation_lang"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(String(5), index=True)  # например: 'en', 'ru'
    name: Mapped[str] = mapped_column(String(256), index=True)

    author: Mapped["Author"] = relationship("Author", back_populates="translations")
