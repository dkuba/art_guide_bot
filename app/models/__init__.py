#app/models/__init__.py
"""
Импорт всех моделей — удобно для ранней регистрации мапперов (Celery/миграции).
Импортируйте этот модуль на старте приложения/воркера: `import app.models`.
"""

from .audio import Audio, AudioType
from .author import Author
from .author_translation import AuthorTranslation
from .painting import Painting
from .painting_translation import PaintingTranslation
from .pending_notification import PendingNotification, NotificationStatus
from .request import Request, RequestStatus
from .subscription import Subscription
from .purchase import Purchase
from .user import User

__all__ = [
    "Audio",
    "AudioType",
    "Author",
    "AuthorTranslation",
    "Painting",
    "PaintingTranslation",
    "PendingNotification",
    "NotificationStatus",
    "Request",
    "RequestStatus",
    "Subscription",
    "Purchase",
    "User",
]
