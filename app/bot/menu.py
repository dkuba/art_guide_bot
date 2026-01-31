# app/bot/menu.py
from __future__ import annotations

import logging
from aiogram import Bot
from aiogram.types import BotCommand

logger = logging.getLogger(__name__)

# Локализованные подписи для кнопки Menu (Bot Commands).
# Языки синхронизированы с вашим i18n (см. app/bot/messages.py).
# При отсутствии языка — используем en.
MENU_TEXTS = {
    "en": {"buy": "Buy subscription", "balance": "Balance", "language": "Language"},
    "ru": {"buy": "Купить подписку", "balance": "Баланс", "language": "Язык"},
    "uk": {"buy": "Придбати підписку", "balance": "Баланс", "language": "Мова"},
    "de": {"buy": "Abo kaufen", "balance": "Kontostand", "language": "Sprache"},
    "fr": {"buy": "Acheter l’abonnement", "balance": "Solde", "language": "Langue"},
    "es": {"buy": "Comprar suscripción", "balance": "Saldo", "language": "Idioma"},
    "it": {"buy": "Acquista abbonamento", "balance": "Saldo", "language": "Lingua"},
    "pt": {"buy": "Comprar assinatura", "balance": "Saldo", "language": "Idioma"},
    "pl": {"buy": "Kup subskrypcję", "balance": "Saldo", "language": "Język"},
    "tr": {"buy": "Abonelik satın al", "balance": "Bakiye", "language": "Dil"},
    "zh": {"buy": "购买订阅", "balance": "余额", "language": "语言"},
    "ja": {"buy": "サブスクリプションを購入", "balance": "残高", "language": "言語"},
    "ko": {"buy": "구독 구매", "balance": "잔액", "language": "언어"},
    "ar": {"buy": "شراء الاشتراك", "balance": "الرصيد", "language": "اللغة"},
    "hi": {"buy": "सदस्यता खरीदें", "balance": "बैलेंस", "language": "भाषा"},
}

def _fallback(lang: str | None) -> str:
    code = (lang or "en").lower().split("-")[0]
    return code if code in MENU_TEXTS else "en"

async def setup_bot_menu(bot: Bot) -> None:
    """
    Регистрирует локализованные команды в кнопке Menu для всех известных языков.
    Безопасно вызывать и при webhook, и при polling.
    """
    # 1) Общий дефолт (на случай, если Telegram не сопоставит язык)
    default = MENU_TEXTS["en"]
    await bot.set_my_commands(
        [
            BotCommand(command="buy", description=default["buy"]),
            BotCommand(command="balance", description=default["balance"]),
            BotCommand(command="language", description=default["language"]),
        ]
    )

    # 2) Перекрываем локализованными вариантами
    for lang, texts in MENU_TEXTS.items():
        try:
            await bot.set_my_commands(
                [
                    BotCommand(command="buy", description=texts["buy"]),
                    BotCommand(command="balance", description=texts["balance"]),
                    BotCommand(command="language", description=texts["language"]),
                ],
                language_code=lang,
            )
        except Exception:
            # Не валимся, просто залогируем
            logger.exception("Failed to set commands for language %s", lang)
