#app/bot/webhook.py
# Вебхук-роутер для Telegram
from __future__ import annotations

import logging
from typing import Any, Dict

from aiogram.types import Update
from fastapi import APIRouter, Header, HTTPException, Request

from app.bot.instance import bot, dp
from app.core.config import settings

WEBHOOK_PATH = getattr(settings, "TG_WEBHOOK_PATH", "/telegram/webhook")
router = APIRouter()
logger = logging.getLogger("bot.webhook")


def _short_update_summary(data: Dict[str, Any]) -> Dict[str, Any]:
    """Сводка для логов без чувствительных данных."""
    out: Dict[str, Any] = {}
    if "message" in data:
        msg = data["message"] or {}
        out["has_message"] = True
        out["message_keys"] = list(msg.keys())
        # Флаг успешной оплаты
        out["successful_payment"] = bool(msg.get("successful_payment"))
        # Кому пришло
        from_user = (msg.get("from") or {})
        out["from_id"] = from_user.get("id")
        out["chat_id"] = (msg.get("chat") or {}).get("id")
    if "pre_checkout_query" in data:
        pcq = data["pre_checkout_query"] or {}
        out["has_pre_checkout_query"] = True
        out["pcq_id"] = pcq.get("id")
        out["pcq_from_id"] = (pcq.get("from") or {}).get("id")
    if "callback_query" in data:
        out["has_callback_query"] = True
    return out


@router.post(WEBHOOK_PATH)
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(None),
):
    # Проверка секрета (если задан)
    secret = getattr(settings, "TG_WEBHOOK_SECRET", None)
    if secret and x_telegram_bot_api_secret_token != secret:
        logger.warning("invalid webhook secret")
        raise HTTPException(status_code=403, detail="Invalid secret token")

    data = await request.json()
    logger.info("webhook update received", extra={"extra": _short_update_summary(data)})

    try:
        update = Update.model_validate(data)  # aiogram v3
    except Exception:
        logger.exception("Failed to validate Update")
        # Возвращаем ok, чтобы Telegram не крутил ретраи бесконечно
        return {"ok": True}

    try:
        await dp.feed_update(bot, update)
    except Exception:
        # Никогда не роняем вебхук — логируем, но отвечаем 200/ok
        logger.exception("Error while processing Telegram update")
        return {"ok": True}

    return {"ok": True}
