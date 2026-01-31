#app\models\pending_notification.py
import enum
from datetime import datetime

from sqlalchemy import (Column, DateTime, Enum, ForeignKey, Integer, String,
                        UniqueConstraint)
from sqlalchemy.orm import relationship

from app.db.base import Base


class NotificationStatus(str, enum.Enum):
    pending = "pending"
    notified = "notified"

class PendingNotification(Base):
    __tablename__ = "pending_notifications"

    __table_args__ = (
        UniqueConstraint(
            "telegram_user_id", "painting_id", "language",
            name="uq_pending_user_painting_lang"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    telegram_user_id = Column(Integer, nullable=False, index=True)
    painting_id = Column(Integer, ForeignKey("paintings.id"), nullable=False)
    language = Column(String, nullable=False)
    status = Column(Enum(NotificationStatus), default=NotificationStatus.pending)
    created_at = Column(DateTime, default=datetime.utcnow)

    painting = relationship("Painting", back_populates="notifications")
