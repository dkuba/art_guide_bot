#app\routes\docs_auth.py
# app/routes/docs_auth.py
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.middleware.auth import AUTH_COOKIE_NAME

router = APIRouter(tags=["docs-auth"])

# В проде cookie должны быть secure=True; для девелопмента можно выключить
SECURE_COOKIES = bool(getattr(settings, "COOKIE_SECURE", False))
COOKIE_MAX_AGE = int(getattr(settings, "COOKIE_MAX_AGE", 3600 * 8))  # 8 часов по умолчанию

@router.get("/docs-login")
def docs_login(token: str | None = None):
    api_token = getattr(settings, "API_TOKEN", None)
    if not token or token != api_token:
        raise HTTPException(status_code=401, detail="Invalid or missing token")

    resp = RedirectResponse(url="/docs")
    resp.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=f"Bearer {token}",
        httponly=True,
        secure=SECURE_COOKIES,  # в dev False, в prod True
        samesite="lax",
        max_age=COOKIE_MAX_AGE,
        path="/",
    )
    return resp

@router.get("/docs-logout")
def docs_logout():
    resp = RedirectResponse(url="/")
    resp.delete_cookie(AUTH_COOKIE_NAME, path="/")
    return resp
