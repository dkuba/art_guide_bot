#app/db/init_models.py
# Просто импортируем все модели, чтобы SQLAlchemy их увидел (Alembic/воркеры)
from app.models.audio import Audio  # noqa: F401
from app.models.author import Author  # noqa: F401
from app.models.author_translation import AuthorTranslation  # noqa: F401
from app.models.painting import Painting  # noqa: F401
from app.models.painting_translation import PaintingTranslation  # noqa: F401
from app.models.pending_notification import PendingNotification  # noqa: F401
from app.models.subscription import Subscription  # noqa: F401
from app.models.purchase import Purchase  # noqa: F401
from app.models.request import Request  # noqa: F401
from app.models.user import User  # noqa: F401
