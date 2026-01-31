#app/models/painting_translation.py
"""
Переводы названия и описания картины.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.painting import Painting


class PaintingTranslation(Base):
    __tablename__ = "painting_translations"
    __table_args__ = (
        UniqueConstraint("painting_id", "language", name="uq_painting_translation_lang"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    painting_id: Mapped[int] = mapped_column(ForeignKey("paintings.id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(String(5), index=True)
    title: Mapped[str] = mapped_column(String(256), index=True)
    # 🔸 теперь описание может отсутствовать при создании переводов title
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    painting: Mapped[Painting] = relationship("Painting", back_populates="translations")
