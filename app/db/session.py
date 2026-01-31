#app/db/session.py
# app/db/session.py
from __future__ import annotations

import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings

logger = logging.getLogger("db.session")

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator:
    """
    Поставщик AsyncSession для FastAPI/бота.
    Логируем открытие/закрытие сессий и id объекта для трассировки.
    """
    async with async_session_factory() as session:
        sid = hex(id(session))
        logger.debug("open AsyncSession %s", sid)
        try:
            yield session
            logger.debug("yielded AsyncSession %s", sid)
        finally:
            logger.debug("close AsyncSession %s", sid)
