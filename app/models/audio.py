#app\models\audio.py
"""
Модель Audio: хранит путь к аудиофайлу, язык и тип (описание, музыка и т. д.).
"""

from enum import Enum

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AudioType(str, Enum):
    DESCRIPTION = "description"
    MUSIC = "music"  # зарезервировано под фоновую музыку или дополнительные звуки


class Audio(Base):
    __tablename__ = "audio"

    __table_args__ = (
        UniqueConstraint("painting_id", "language", "type", name="uq_audio_painting_lang_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    painting_id: Mapped[int] = mapped_column(ForeignKey("paintings.id"))
    language: Mapped[str] = mapped_column(String, index=True)
    s3_path: Mapped[str] = mapped_column(String)
    type: Mapped[AudioType] = mapped_column(SqlEnum(AudioType))

    painting = relationship("Painting", back_populates="audio_files")
