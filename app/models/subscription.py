#app/models/subscription.py
from __future__ import annotations

from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    type: Mapped[str] = mapped_column(String(10), nullable=False)          # "year", …
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)

    user: Mapped["User"] = relationship(
        back_populates="subscription",
        lazy="raise_on_sql",
    )

    def __repr__(self) -> str:
        return f"<Subscription user_id={self.user_id} type={self.type} valid_until={self.valid_until}>"
