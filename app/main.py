# app/main.py
from __future__ import annotations

from fastapi import FastAPI

from app.api.routers import authors, paintings
from app.bot.handlers import register_handlers
from app.bot.instance import bot, dp
from app.bot.webhook import router as webhook_router
from app.bot.menu import setup_bot_menu
from app.core.config import settings
from app.core.openapi import enable_bearer_security
from app.middleware.auth import AuthMiddleware
from app.core.logger import setup_logging

# Единая настройка логирования (до создания приложения)
setup_logging()

app = FastAPI(title="Artivo API", version="1.0.0")

# Глобальное Bearer-требование в схеме OpenAPI (кнопка Authorize в Swagger)
enable_bearer_security(app)

# Подключаем middleware аутентификации
app.add_middleware(AuthMiddleware)

# Роутеры API
app.include_router(paintings.router)
app.include_router(authors.router)
app.include_router(webhook_router)  # вебхук Телеграма

# Роуты для логина/логаута в /docs через cookie
from app.routes.docs_auth import router as docs_auth_router  # импорт после app

app.include_router(docs_auth_router)

# Подключаем хендлеры aiogram один раз
register_handlers(dp)


# Lifespan: настроить webhook при старте
@app.on_event("startup")
async def on_startup():
    if getattr(settings, "TG_USE_WEBHOOK", True):
        await bot.set_webhook(
            url=settings.TG_WEBHOOK_URL,
            secret_token=getattr(settings, "TG_WEBHOOK_SECRET", None),
            allowed_updates=["message","callback_query","pre_checkout_query"],
            drop_pending_updates=True,
        )
    else:
        await bot.delete_webhook(drop_pending_updates=True)

    # 👇 регистрируем локализованное меню возле поля ввода
    await setup_bot_menu(bot)

@app.on_event("shutdown")
async def on_shutdown():
    await bot.session.close()

@app.get("/")
async def root():
    return {"message": "Welcome to Artivo API"}
