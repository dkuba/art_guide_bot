#app/celery_app.py
import os

from celery import Celery
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# 👇 Ранний импорт всех моделей, чтобы у воркера всегда были зарегистрированы мапперы
# (исключает ошибки вида "expression 'Purchase' failed to locate a name")
import app.db.init_models  # noqa: F401
import app.models          # noqa: F401

broker_url = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/0")
result_backend = os.getenv("CELERY_RESULT_BACKEND", "redis://redis:6379/1")

celery = Celery(
    "artivo_app",
    broker=broker_url,
    backend=result_backend,
    include=["app.tasks.generate_description"],
)

celery.conf.update(
    worker_cancel_long_running_tasks_on_connection_loss=True,  # заранее, как будет в Celery 6
    worker_prefetch_multiplier=1,  # полезно для длинных задач
    broker_connection_retry_on_startup=True,   # ждать брокер при старте
    broker_connection_max_retries=0,           # бесконечные попытки
    broker_pool_limit=None,                    # не душить пул коннектов (или поставьте 10–20)
    broker_transport_options={
        "visibility_timeout": 3600,            # безопасно для Redis-транспорта
        "socket_timeout": 10,
        "socket_connect_timeout": 10,
        "health_check_interval": 30,           # PING раз в 30с
        "retry_on_timeout": True,
    },
    result_backend_transport_options={
        "socket_timeout": 10,
        "retry_on_timeout": True,
    },
)
