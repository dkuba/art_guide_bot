# tests/test_audio_endpoint.py
import pytest

from app.core.config import settings
from app.models.painting import Painting
from app.models.painting_translation import PaintingTranslation
from app.models.audio import Audio, AudioType

# Один раз определяем заголовки с токеном для миддлвари
AUTH_HEADERS = {"Authorization": "Bearer TEST_TOKEN"}


@pytest.mark.asyncio
async def test_audio_serves_file_when_exists(db, client, monkeypatch):
    # Настраиваем токен для мидлвари
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    # Подготовка данных: картина + перевод + аудио
    p = Painting()
    db.add(p)
    await db.flush()
    db.add(PaintingTranslation(painting_id=p.id, language="ru", title="Мона Лиза", description="текст"))
    db.add(Audio(painting_id=p.id, language="ru", s3_path="audio/x.ogg", type=AudioType.DESCRIPTION))
    await db.commit()

    # Патчим символ, который использует роутер (импорт по имени в модуле paintings)
    async def fake_download_from_s3(*args, **kwargs) -> bytes:
        return b"OggS_FAKE_BYTES"

    from app.api.routers import paintings as paintings_router
    monkeypatch.setattr(paintings_router, "download_from_s3", fake_download_from_s3)

    r = await client.get(f"/paintings/{p.id}/audio/ru", headers=AUTH_HEADERS)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("audio/ogg")
    body = await r.aread()
    assert body.startswith(b"OggS_FAKE_BYTES")


@pytest.mark.asyncio
async def test_audio_queues_generation_when_missing(db, client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    # Есть перевод, но нет аудио — ожидаем pending и постановку задачи
    p = Painting()
    db.add(p)
    await db.flush()
    db.add(
        PaintingTranslation(
            painting_id=p.id,
            language="ru",
            title="Мона Лиза",
            description="какой-то текст",
        )
    )
    await db.commit()

    called = {"ok": False}

    def fake_apply_async(*args, **kwargs):
        called["ok"] = True

    from app.api.routers import paintings as paintings_router
    # Патчим task-объект, ИМЕННО тот, что импортирован в модуле роутера
    monkeypatch.setattr(
        paintings_router.generate_description_and_audio, "apply_async", fake_apply_async
    )

    r = await client.get(f"/paintings/{p.id}/audio/ru", headers=AUTH_HEADERS)
    assert r.status_code == 200
    js = r.json()
    assert js["status"] == "pending"
    assert called["ok"] is True


@pytest.mark.asyncio
async def test_audio_full_cycle_when_no_text_and_no_audio(db, client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    # Ни перевода, ни аудио — ожидаем pending и постановку "полного цикла"
    p = Painting()
    db.add(p)
    await db.flush()
    await db.commit()

    called = {"ok": False}

    def fake_apply_async(*args, **kwargs):
        called["ok"] = True

    from app.api.routers import paintings as paintings_router
    monkeypatch.setattr(
        paintings_router.generate_description_and_audio, "apply_async", fake_apply_async
    )

    r = await client.get(f"/paintings/{p.id}/audio/ru", headers=AUTH_HEADERS)
    assert r.status_code == 200
    js = r.json()
    assert js["status"] == "pending"
    assert called["ok"] is True
