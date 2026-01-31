#app\models\painting.py
"""
Модель картины (без названия и описания, мультиязычность через PaintingTranslation).
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Painting(Base):
    __tablename__ = "paintings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id", ondelete="SET NULL"), nullable=True)

    author: Mapped["Author"] = relationship("Author", back_populates="paintings")
    translations: Mapped[list["PaintingTranslation"]] = relationship("PaintingTranslation",
                                                                     back_populates="painting", cascade="all, delete-orphan")
    audio_files: Mapped[list["Audio"]] = relationship("Audio", back_populates="painting")

    notifications: Mapped[list["PendingNotification"]] = relationship("PendingNotification",
                                                                      back_populates="painting")

