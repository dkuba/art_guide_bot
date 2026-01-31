# tests/test_auth.py
import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_public_root_is_accessible(client, monkeypatch):
    # Публичный маршрут должен открываться без токена
    r = await client.get("/")
    assert r.status_code == 200
    assert r.json().get("message") == "Welcome to Artivo API"


@pytest.mark.asyncio
async def test_protected_requires_auth(client, monkeypatch):
    # Задаём API_TOKEN на время теста
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    # Защищённый маршрут должен возвращать 403 без токена/куки
    r = await client.get("/paintings")
    assert r.status_code == 403
    assert r.json().get("detail") in {"Forbidden"}


@pytest.mark.asyncio
async def test_docs_cookie_flow_and_openapi(client, monkeypatch):
    monkeypatch.setattr(settings, "API_TOKEN", "TEST_TOKEN")

    # Без авторизации /docs недоступен (401 с подсказкой)
    r1 = await client.get("/docs")
    assert r1.status_code == 401
    assert "Unauthorized" in r1.text

    # Логинимся через /docs-login — устанавливается HttpOnly cookie и редиректит на /docs
    r2 = await client.get("/docs-login?token=TEST_TOKEN", follow_redirects=True)
    assert r2.status_code == 200  # Swagger UI
    # Теперь /openapi.json должен открываться (cookie прикреплена клиентом)
    r3 = await client.get("/openapi.json")
    assert r3.status_code == 200
    schema = r3.json()
    # Проверим, что схема действительно JSON и есть securitySchemes
    assert "components" in schema and "securitySchemes" in schema["components"]
