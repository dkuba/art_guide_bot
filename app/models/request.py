"""
Модель запроса пользователя на генерацию описания и озвучки.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.painting import Painting


class RequestStatus(enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"


class Request(Base):
    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # При удалении пользователя/картины оставляем запрос и зануляем FK
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    painting_id: Mapped[int | None] = mapped_column(
        ForeignKey("paintings.id", ondelete="SET NULL"), nullable=True, index=True
    )

    language: Mapped[str] = mapped_column(String(5))
    query: Mapped[str] = mapped_column(String(256))
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus), default=RequestStatus.pending, nullable=False
    )

    llm_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    tts_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # ORM-связи
    user: Mapped["User"] = relationship("User", back_populates="requests")
    painting: Mapped["Painting"] = relationship("Painting")

    def __repr__(self) -> str:
        return f"<Request id={self.id} user_id={self.user_id} status={self.status.value}>"
