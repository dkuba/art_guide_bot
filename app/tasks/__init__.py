#app/tasks/__init__.py
# Инициализация задач Celery
# ВАЖНО: ранний импорт моделей, чтобы SQLAlchemy увидел их до первого обращения
import app.db.init_models  # noqa: F401
import app.models          # noqa: F401
