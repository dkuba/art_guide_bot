#app\middleware\auth.py
# app/middleware/auth.py
from typing import Iterable

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

AUTH_COOKIE_NAME = "Authorization"  # хранит строку вида "Bearer <token>"

# Пути/префиксы, которые НЕ требуют аутентификации
WEBHOOK_PATH = getattr(settings, "TG_WEBHOOK_PATH", "/telegram/webhook")

EXCLUDE_PATHS: set[str] = {
    "/",                # корень
    WEBHOOK_PATH,       # вебхук Телеграма
    "/docs-login",      # логин для UI доков
    "/docs-logout",     # логаут для UI доков
    "/favicon.ico",     # чтобы не ловить 500 на иконку
}
EXCLUDE_PREFIXES: tuple[str, ...] = (
    # Ничего не исключаем для /docs, /redoc, /openapi.json — они должны быть защищены
    # Добавляй публичные префиксы по мере необходимости, напр.: "/public"
)

def _is_excluded(path: str, prefixes: Iterable[str] = EXCLUDE_PREFIXES) -> bool:
    return path in EXCLUDE_PATHS or any(path.startswith(p) for p in prefixes)

class AuthMiddleware(BaseHTTPMiddleware):
    """
    Глобальная проверка Bearer-токена для всех запросов, кроме исключений.
    Поддерживает:
      - Authorization: Bearer <token> (заголовок)
      - cookie Authorization="Bearer <token>" (для /docs UI)
    """

    def __init__(self, app, *, cookie_name: str = AUTH_COOKIE_NAME):
        super().__init__(app)
        self.cookie_name = cookie_name

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Разрешаем preflight и исключённые пути
        if request.method == "OPTIONS" or _is_excluded(path):
            return await call_next(request)

        api_token = getattr(settings, "API_TOKEN", None)
        if not api_token:
            return JSONResponse(
                status_code=500,
                content={"detail": "Server auth not configured"},
            )

        # 1) Authorization header
        token: str | None = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1]

        # 2) HttpOnly cookie (для /docs UI)
        if not token:
            cookie_auth = request.cookies.get(self.cookie_name)
            if cookie_auth and cookie_auth.startswith("Bearer "):
                token = cookie_auth.split(" ", 1)[1]

        if token != api_token:
            # Для UX доков / схемы — отдаём 401 с подсказкой
            if path in ("/docs", "/redoc", "/openapi.json"):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Unauthorized: open /docs-login?token=<API_TOKEN> first"},
                )
            # В middleware не бросаем исключение — возвращаем ответ,
            # иначе возможен ExceptionGroup/TaskGroup в AnyIO v4.
            return JSONResponse(status_code=403, content={"detail": "Forbidden"})

        return await call_next(request)
