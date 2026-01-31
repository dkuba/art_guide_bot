#app/core/logger.py
"""
Единая конфигурация логирования для сервиса и бота.

Использование:
    from app.core.logger import setup_logging
    setup_logging()

Переменные окружения:
    LOG_LEVEL=DEBUG|INFO|WARNING|ERROR
    SQL_ECHO=true|false  (если true — поднимем уровень sqlalchemy.engine до INFO)
    LOG_JSON=true        (если true — формат приблизим к JSON)
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict


class _JsonishFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "ts": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        # Добавим стандартные поля, если есть
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            payload.update(record.extra)  # type: ignore[arg-type]
        # Короткая вырезка трейсбека при exception()
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)[:2000]
        return json.dumps(payload, ensure_ascii=False)


class _PlainFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("[%(asctime)s] %(levelname)s %(name)s: %(message)s", "%H:%M:%S")


def setup_logging(level: str | None = None) -> None:
    lvl = (level or os.getenv("LOG_LEVEL") or "INFO").upper()
    use_json = (os.getenv("LOG_JSON", "false").lower() in {"1", "true", "yes"})

    root = logging.getLogger()
    # Сбросим стандартные обработчики (если basicConfig уже вызывался)
    for h in list(root.handlers):
        root.removeHandler(h)

    root.setLevel(getattr(logging, lvl, logging.INFO))

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonishFormatter() if use_json else _PlainFormatter())
    root.addHandler(handler)

    # Чуть приглушим шумные логгеры
    logging.getLogger("aiogram").setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    # Управление болтливостью SQLAlchemy
    if os.getenv("SQL_ECHO", "false").lower() in {"1", "true", "yes"}:
        logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)
    else:
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    logging.getLogger(__name__).info("Logging initialized", extra={"extra": {"level": lvl, "json": use_json}})
