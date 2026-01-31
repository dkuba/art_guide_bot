# tests/test_painting_api.py
import pytest
from app.core.config import settings
from app.models.painting import Painting

AUTH_HEADERS = {"Authorization": "Bearer TEST_TOKEN"}
LIST_URL = "/paintings/"  # важно: со слэшем на конце


def _extract_items(payload):
    """
    Поддерживаем оба варианта ответа: список или {"items": [...]}
    """
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return payload["items"]
    return None


@pytest.mark.asyncio
async def test_list_paintings_empty(db, client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    r = await client.get(LIST_URL, headers=AUTH_HEADERS)
    assert r.status_code == 200

    items = _extract_items(r.json())
    assert items is not None
    assert items == []


@pytest.mark.asyncio
async def test_list_paintings_returns_inserted_item(db, client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    p = Painting()
    db.add(p)
    await db.flush()
    await db.commit()

    r = await client.get(LIST_URL, headers=AUTH_HEADERS)
    assert r.status_code == 200

    items = _extract_items(r.json())
    assert isinstance(items, list)
    assert any(isinstance(it, dict) and it.get("id") == p.id for it in items)


@pytest.mark.asyncio
async def test_get_painting_detail(db, client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    p = Painting()
    db.add(p)
    await db.flush()
    await db.commit()

    r = await client.get(f"/paintings/{p.id}", headers=AUTH_HEADERS)
    assert r.status_code == 200
    payload = r.json()
    assert isinstance(payload, dict)
    assert payload.get("id") == p.id


@pytest.mark.asyncio
async def test_get_painting_detail_404_for_unknown(client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    r = await client.get("/paintings/999999", headers=AUTH_HEADERS)
    assert r.status_code in (404, 422)
