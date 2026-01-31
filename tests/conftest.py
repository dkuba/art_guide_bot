#tests\conftest.py
import os
import time

# ВАЖНО: переменные окружения до импорта Celery!
os.environ["CELERY_BROKER_URL"] = "memory://"
os.environ["CELERY_RESULT_BACKEND"] = "cache+memory://"
os.environ["TG_BOT_TOKEN"] = "123:FAKE-TOKEN-FOR-TESTS"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"

from app.celery_app import celery

celery.conf.update(
    task_always_eager=True,
    task_eager_propagates=True,
)

import asyncio
import sys

import nest_asyncio
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app

# nest_asyncio.apply()


sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

@pytest_asyncio.fixture(scope="function", autouse=True)
async def prepare_database():
    # Удалить файл, если есть
    if os.path.exists("./test.db"):
        os.remove("./test.db")
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()
    # if os.path.exists("./test.db"):
    #     os.remove("./test.db")

@pytest_asyncio.fixture(scope="function")
async def db():
    # Используем тот же engine, что и везде!
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False, future=True)
    AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    async with AsyncSessionLocal() as session:
        yield session
    await engine.dispose()

@pytest_asyncio.fixture
async def client(db):
    async def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
