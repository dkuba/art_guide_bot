#app\crud\pending_notification.py
# app/crud/pending_notification.py
from sqlalchemy import select, update

from app.models.pending_notification import (NotificationStatus,
                                             PendingNotification)


class PendingNotificationCRUD:
    async def create(self, db, telegram_user_id: int, painting_id: int, language: str):
        notif = PendingNotification(
            telegram_user_id=telegram_user_id,
            painting_id=painting_id,
            language=language,
        )
        db.add(notif)
        await db.commit()
        await db.refresh(notif)
        return notif

    async def get_pending_for_painting(self, db, painting_id: int, language: str):
        result = await db.execute(
            select(PendingNotification).where(
                PendingNotification.painting_id == painting_id,
                PendingNotification.language == language,
                PendingNotification.status == NotificationStatus.pending,
            )
        )
        return result.scalars().all()

    async def mark_notified(self, db, notif_id: int):
        await db.execute(
            update(PendingNotification)
            .where(PendingNotification.id == notif_id)
            .values(status=NotificationStatus.notified)
        )
        await db.commit()

pending_notification_crud = PendingNotificationCRUD()
