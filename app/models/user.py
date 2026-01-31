#app/models/user.py
from __future__ import annotations

from datetime import datetime
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Date, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from .subscription import Subscription
    from .purchase import Purchase
    from .request import Request


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Поля, соответствующие миграциям и использованию в коде/боте
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="ru")

    is_test: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    # Лимит бесплатных описаний
    free_descriptions_used: Mapped[int] = mapped_column(nullable=False, default=0)

    # Один-к-одному: подписка пользователя.
    subscription: Mapped[Optional["Subscription"]] = relationship(
        back_populates="user",
        uselist=False,
        lazy="raise_on_sql",
        cascade="all, delete-orphan",
    )

    # Покупки пользователя (один-ко-многим)
    purchases: Mapped[List["Purchase"]] = relationship(
        back_populates="user",
        lazy="raise_on_sql",
        cascade="all, delete-orphan",
    )

    # Запросы (один-ко-многим); ondelete в модели Request = SET NULL, каскад не нужен
    requests: Mapped[List["Request"]] = relationship(
        back_populates="user",
        lazy="raise_on_sql",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} tg={self.telegram_id} lang={self.language}>"
