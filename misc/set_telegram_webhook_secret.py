"""
Установить вебхук.

Применяется если изменился url или секрет.
"""
from aiogram import Bot
import os, asyncio

from dotenv import load_dotenv

load_dotenv()

async def main():
    bot = Bot(token=os.getenv("TG_BOT_TOKEN"))
    await bot.set_webhook(
        url=os.getenv("TG_WEBHOOK_URL"),
        secret_token=os.getenv("TG_WEBHOOK_SECRET"),
    )
    await bot.session.close()

asyncio.run(main())
