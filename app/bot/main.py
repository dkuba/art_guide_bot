#app/bot/main.py
from __future__ import annotations

import asyncio

from app.bot.handlers import register_handlers
from app.bot.instance import bot, dp
from app.core.config import settings
from app.core.logger import setup_logging

# Инициализируем логирование до старта бота
setup_logging()

register_handlers(dp)


async def start_bot():
    try:
        if settings.TG_USE_WEBHOOK:
            await bot.set_webhook(
                url=settings.TG_WEBHOOK_URL,
                drop_pending_updates=True
            )
        else:
            await bot.delete_webhook(drop_pending_updates=True)
            await dp.start_polling(bot)
    finally:
        # 🔥 Гарантированно закрываем сессию даже при ошибках
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(start_bot())
