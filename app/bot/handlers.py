# app/bot/handlers.py
"""
Обработчики команд Telegram-бота и пользовательских запросов (i18n-ready).
Все пользовательские сообщения проходят через app.bot.messages.msg(...)
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Optional, Tuple

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    ReplyKeyboardRemove, ErrorEvent,
)
from sqlalchemy import and_, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

# ✅ модели
from app.models.subscription import Subscription
from app.models.user import User
from app.models.purchase import Purchase
from app.models.audio import Audio, AudioType
from app.models.painting_translation import PaintingTranslation

# ✅ конфиг/DAO
from app.core.config import settings
from app.crud.user import user_crud
from app.db.session import get_db
from app.services.dedube import mark_seen, acquire_user_gen_lock

# ✅ сервисы/таски проекта
from app.services.s3 import download_from_s3
from app.services.parse_painting import find_painting_and_author_any_lang, LLM_NOTES_SENTINEL
from app.tasks.generate_description import (
    generate_and_create_new_painting,
    generate_description_and_audio,
)

# ✅ утилиты/i18n
from app.utils.ids import tid
from app.bot.messages import msg, lang_label, DEFAULT_LANG, LANG_NAMES_WITH_FLAGS

router = Router()
logger = logging.getLogger("bot.handlers")
paylog = logging.getLogger("bot.payments")

# ----------------- Утилиты языка ----------------- #

# Буквенные токены из любого алфавита (исключаем цифры и подчёркивание)
LETTER_TOKEN_RE = re.compile(r"[^\W\d_]+", flags=re.UNICODE)
# Есть ли хотя бы одна буква любого алфавита
HAS_LETTER_RE = re.compile(r"[^\W\d_]", flags=re.UNICODE)
# CJK (китайский/японский/корейский) — для более мягкого порога длины
HAS_CJK_RE = re.compile(r"[\u3400-\u9FFF\U00020000-\U0002FFFF]")

def extract_letter_tokens(text: str) -> list[str]:
    return LETTER_TOKEN_RE.findall(text or "")

def has_any_letter(text: str) -> bool:
    return bool(HAS_LETTER_RE.search(text or ""))

def looks_like_naive_split(src: str, title: str | None, author: str | None) -> bool:
    # Нормализуем: убираем всё, кроме букв/цифр (Unicode), в нижний регистр
    def _norm(s: str) -> str:
        s = s or ""
        s = s.lower()
        # \w в Unicode включает буквы+цифры+_, поэтому сначала уберём всё не \w, потом уберём _
        s = re.sub(r"[^\w]+", "", s, flags=re.UNICODE)
        return s.replace("_", "")
    return (not title and not author) or (_norm((title or "") + (author or "")) == _norm(src))

def _norm_lang(lang: str | None) -> str:
    if not lang:
        return DEFAULT_LANG
    return lang if lang in LANG_NAMES_WITH_FLAGS else DEFAULT_LANG

def _tg_lang(message: Message | CallbackQuery) -> str | None:
    l = getattr(getattr(message, "from_user", None), "language_code", None)
    return _norm_lang(l) if l else None

async def _resolve_user_lang(telegram_user_id: int, fallback: str | None) -> str:
    async for db in get_db():
        user = await user_crud.get_by_telegram_id(db, telegram_user_id)
        if user and user.language:
            return _norm_lang(user.language)
    return _norm_lang(fallback)

# ----------------- i18n локальные ----------------- #
CHOOSE_PLAN_TEXT = {
    "ru": "Выберите вариант подписки:",
    "en": "Choose a subscription plan:",
    # "uk": "Виберіть варіант підписки:", пока оставим 4 языка
    "de": "Wähle ein Abonnement:",
    "fr": "Choisissez une offre d’abonnement :",
    # "es": "Elige un plan de suscripción:",
    # "it": "Scegli un piano di abbonamento:",
    # "pt": "Escolha um plano de assinatura:",
    # "pl": "Wybierz plan subskrypcji:",
    # "tr": "Bir abonelik planı seçin:",
    # "ar": "اختر خطة اشتراك:",
    # "hi": "सदस्यता योजना चुनें:",
    # "zh": "选择订阅方案：",
    # "ja": "サブスクリプションプランを選択してください：",
    # "ko": "구독 요금제를 선택하세요:",
}

# Универсальный блокирующий текст, когда пользователь пытается купить план
# ниже/равный текущему (мы показываем текущий и желаемый планы + дату).
BLOCK_LOWER_OR_EQUAL_TEXT = {
    "ru": "У вас уже активна подписка «{current}» до {date}. Покупка тарифа «{desired}» недоступна. Можно только повысить уровень подписки.",
    "en": "You already have an active “{current}” subscription until {date}. Buying “{desired}” is not allowed. You can only upgrade to a higher plan.",
    # "uk": "У вас уже є активна підписка «{current}» до {date}. Купівля «{desired}» недоступна. Можна лише підвищити рівень підписки.",
    "de": "Du hast bereits ein aktives „{current}“-Abo bis {date}. Der Kauf von „{desired}“ ist nicht erlaubt. Ein Upgrade auf einen höheren Tarif ist möglich.",
    "fr": "Vous avez déjà un abonnement « {current} » actif jusqu’au {date}. L’achat de « {desired} » n’est pas autorisé. Vous pouvez uniquement passer à une offre supérieure.",
    # "es": "Ya tienes una suscripción «{current}» activa hasta el {date}. No se permite comprar «{desired}». Solo puedes pasar a un plan superior.",
    # "it": "Hai già un abbonamento «{current}» attivo fino al {date}. L’acquisto di «{desired}» non è consentito. Puoi solo effettuare un upgrade a un piano superiore.",
    # "pt": "Você já tem uma assinatura “{current}” ativa até {date}. Não é permitido comprar “{desired}”. Só é possível fazer upgrade para um plano superior.",
    # "pl": "Masz już aktywną subskrypcję „{current}” do {date}. Zakup „{desired}” jest niedozwolony. Możesz jedynie przejść na wyższy plan.",
    # "tr": "{date} tarihine kadar aktif “{current}” aboneliğiniz var. “{desired}” satın alınamaz. Yalnızca daha yüksek bir plana yükseltebilirsiniz.",
    # "ar": "لديك اشتراك «{current}» نشط حتى {date}. لا يُسمح بشراء «{desired}». يمكنك فقط الترقية إلى خطة أعلى.",
    # "hi": "आपके पास {date} तक सक्रिय “{current}” सदस्यता है। “{desired}” खरीदना अनुमत नहीं है। आप केवल उच्चतर प्लान पर अपग्रेड कर सकते हैं।",
    # "zh": "你已拥有有效期至 {date} 的「{current}」订阅。无法购买「{desired}」。你只能升级到更高级别的方案。",
    # "ja": "すでに {date} まで有効な「{current}」のサブスクリプションがあります。「{desired}」の購入はできません。上位プランへのアップグレードのみ可能です。",
    # "ko": "{date}까지 유효한 “{current}” 구독이 이미 있습니다. “{desired}”는 구매할 수 없습니다. 상위 요금제로만 업그레이드할 수 있습니다.",
}

def _t(lang: str, table: dict, **kw) -> str:
    base = table.get(lang) or table["en"]
    return base.format(**kw)

# ----------------- Подписка и лимиты ----------------- #
async def _get_active_sub(db: AsyncSession, user_id: int) -> Optional[Subscription]:
    today = date.today()
    return await db.scalar(
        select(Subscription).where(and_(Subscription.user_id == user_id, Subscription.valid_until >= today))
    )

async def _has_active_sub(db: AsyncSession, user_id: int) -> bool:
    return (await _get_active_sub(db, user_id)) is not None

def _free_left(user: User) -> int:
    used = int(user.free_descriptions_used or 0)
    return max(0, 10 - used)

# ----------------- Планы и цены ----------------- #
PLAN_DAYS = {"day": 1, "month": 30, "year": 365}
PLAN_RANK = {"day": 0, "month": 1, "year": 2}

def _plan_price(plan: str) -> int:
    if plan == "day":
        return getattr(settings, "STARS_PRICE_DAY", 300)
    if plan == "month":
        return getattr(settings, "STARS_PRICE_MONTH", 500)
    if plan == "year":
        return getattr(settings, "STARS_PRICE_YEAR", 2000)
    raise ValueError("Unknown plan")

def _plan_labels(lang: str, plan: str) -> Tuple[str, str, str]:
    lang = lang if lang in ("ru", "en") else "en"
    if plan == "day":
        return ("Artivo — дневной доступ", "Неограниченное прослушивание на 24 часа.", "День") if lang == "ru" \
            else ("Artivo — Day Pass", "Unlimited listening for 24 hours.", "Day")
    if plan == "month":
        return ("Artivo — месячная подписка", "Неограниченное прослушивание на 30 дней.", "Месяц") if lang == "ru" \
            else ("Artivo — Monthly subscription", "Unlimited listening for 30 days.", "Month")
    if plan == "year":
        return ("Artivo — годовая подписка", "Неограниченное прослушивание на 12 месяцев.", "Год") if lang == "ru" \
            else ("Artivo — Annual subscription", "Unlimited listening for 12 months.", "Year")
    raise ValueError("Unknown plan")

def _plan_label_only(lang: str, plan: str) -> str:
    return _plan_labels(lang, plan)[2]

def _infer_plan_from_sub(sub: Subscription) -> Optional[str]:
    """Если sub.type отсутствует, пытаемся оценить по оставшимся дням."""
    p = getattr(sub, "type", None)
    if p in PLAN_RANK:
        return p
    try:
        days_left = (sub.valid_until - date.today()).days
        if days_left >= 335:
            return "year"
        if days_left >= 25:
            return "month"
        return "day"
    except Exception:
        return None

def _is_purchase_allowed(active_plan: Optional[str], desired_plan: str) -> bool:
    """
    Правила:
    - None -> можно всё
    - 'day' -> можно 'month' или 'year' (day запрещаем, чтобы не продлевать day)
    - 'month' -> можно только 'year'
    - 'year' -> можно 'year' (продление), day/month запрещаем
    """
    if active_plan is None:
        return True
    if active_plan == "day":
        return desired_plan in {"month", "year"}
    if active_plan == "month":
        return desired_plan == "year"
    if active_plan == "year":
        return desired_plan == "year"
    # На всякий случай — если пришло что-то иное, разрешим только апгрейд по рангу
    return PLAN_RANK.get(desired_plan, -1) > PLAN_RANK.get(active_plan, 99)

DEMO_LINKS: dict[str, list[str]] = {
    "demo_monalisa": [
        "Мона Лиза - Леонардо да Винчи",
        "Mona Lisa - Leonardo da Vinci",
        "La Joconde - Léonard de Vinci",
    ],
    "demo_ninthwave": [
        "Девятый вал - Айвазовский",
        "The Ninth Wave - Aivazovsky",
        "La Neuvième Vague - Aïvazovski",
    ],
    "demo_kiss": [
        "Поцелуй - Густав Климт",
        "The Kiss - Gustav Klimt",
        "Der Kuss - Gustav Klimt",
        "Le Baiser - Gustav Klimt",
    ],
}


async def _handle_demo_deeplink(message: Message, payload: str) -> None:
    """
    Обработка deep-link вида /start <payload> для демо-озвучек.
    Ищем картину, проверяем готовое аудио на языке пользователя,
    иначе — ставим генерацию.
    """
    # язык пользователя
    lang = await _resolve_user_lang(message.from_user.id, _tg_lang(message))

    # подстраховка от «пустого» payload
    queries = DEMO_LINKS.get(payload) or []
    if not queries:
        await message.answer(msg("unknown_error", lang))
        return

    # небольшая «я печатаю» анимация
    try:
        await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    except Exception:
        pass

    async for db in get_db():
        painting_id: int | None = None
        parsed_title: str | None = None
        parsed_author: str | None = None

        # Перебираем варианты запроса (RU/EN/FR/DE) — берём первый успешный
        for q in queries:
            pid, aid, t, a = await find_painting_and_author_any_lang(
                db, q, use_llm=True, min_conf=0.65
            )
            if pid:
                painting_id = pid
                parsed_title, parsed_author = t, a
                break
            # если LLM дал оба поля — можно будет создать новую картину
            if not painting_id and t and a:
                parsed_title, parsed_author = t, a

        if painting_id:
            # 1) Пытаемся отдать готовое аудио
            audio_stmt = (
                select(Audio.s3_path)
                .where(
                    and_(
                        Audio.painting_id == painting_id,
                        Audio.language == lang,
                        Audio.type == AudioType.DESCRIPTION,
                    )
                )
                .limit(1)
            )
            audio_path: str | None = (await db.execute(audio_stmt)).scalar()
            if audio_path:
                try:
                    await message.bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VOICE)
                except Exception:
                    pass
                audio_bytes = await download_from_s3(audio_path)
                await message.answer_voice(
                    BufferedInputFile(audio_bytes, filename=f"artivo_{painting_id}_{lang}.ogg"),
                    caption=msg("voice_ready", lang),
                )
                # ⚠️ В демо НЕ списываем бесплатный лимит
                return

            # 2) Аудио нет — ставим задачу генерации (описание+озвучка)
            has_tr_stmt = select(exists().where(and_(
                PaintingTranslation.painting_id == painting_id,
                PaintingTranslation.language == lang
            )))
            (has_translation,) = (await db.execute(has_tr_stmt)).one()

            task_id = tid("gdaa", str(painting_id), lang)

            # allow only one concurrent generation per user

            # if not await acquire_user_gen_lock(message.from_user.id, ttl=300):
            #     await message.answer(msg("user_gen_busy", lang))
            #     return

            generate_description_and_audio.apply_async(
                args=[painting_id, lang, message.from_user.id],
                task_id=task_id,
                ignore_result=True,
            )
            note = "" if has_translation else msg("tts_pending_note", lang)
            await message.answer(msg("tts_pending", lang, note=note))
            return

        # 3) Если картину не нашли, но LLM дал корректные title+author — создаём новую
        safe_title = (parsed_title or "").strip()
        safe_author = (parsed_author or "").strip()
        if safe_title and safe_author:
            task_id = tid("gcnp", safe_title, safe_author, lang)
            generate_and_create_new_painting.apply_async(
                args=[safe_title, safe_author, lang, message.from_user.id],
                task_id=task_id,
                ignore_result=True,
            )
            await message.answer(msg("new_request_ack", lang, title=safe_title, author=safe_author))
            return

    # Фолбэк
    await message.answer(msg("unknown_error", lang))

# ----------------- Клавиатуры и инвойсы ----------------- #
def _kb_buy(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"{_plan_label_only(lang, 'day')} • {_plan_price('day')}⭐", callback_data="buy:day"),
                InlineKeyboardButton(text=f"{_plan_label_only(lang, 'month')} • {_plan_price('month')}⭐", callback_data="buy:month"),
            ],
            [InlineKeyboardButton(text=f"{_plan_label_only(lang, 'year')} • {_plan_price('year')}⭐", callback_data="buy:year")],
        ]
    )

async def _send_invoice_for_plan(message: Message, plan: str, preferred_lang: Optional[str]) -> None:
    lang = _norm_lang(preferred_lang or _tg_lang(message) or DEFAULT_LANG)
    title, description, label = _plan_labels(lang, plan)
    amount = _plan_price(plan)
    payload = f"user:{message.from_user.id}:{plan}:{amount}"
    await message.bot.send_invoice(
        chat_id=message.chat.id,
        title=title,
        description=description,
        payload=payload,
        provider_token="",  # Stars → пустая строка
        currency="XTR",
        prices=[LabeledPrice(label=label, amount=amount)],
    )
    paylog.info("send_invoice ok", extra={"extra": {"tg_user_id": message.from_user.id, "payload": payload, "plan": plan}})

# ----------------- Команды ----------------- #
@router.message(Command("start"))
async def handle_start(message: Message):
    if not await _ensure_access(message):
        return

    async for db in get_db():
        user = await user_crud.get_by_telegram_id(db, message.from_user.id)
        if not user:
            user = await user_crud.create(
                db, message.from_user.id, message.from_user.username, language=_tg_lang(message) or "en"
            )
            await db.commit()
        break

    # разбираем payload у команды /start (прилетает с лендинга)
    raw_text = (message.text or "").strip()
    parts = raw_text.split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""

    if payload in DEMO_LINKS:
        await _handle_demo_deeplink(message, payload)
        return

    lang = await _resolve_user_lang(message.from_user.id, _tg_lang(message))
    await message.answer(msg("start", lang))

@router.message(Command("balance"))
async def handle_balance(message: Message):
    if not await _ensure_access(message):
        return
    async for db in get_db():
        user = await user_crud.get_by_telegram_id(db, message.from_user.id)
        if not user:
            user = await user_crud.create(
                db, message.from_user.id, message.from_user.username, language=_tg_lang(message) or "en"
            )
            await db.commit()

        lang = await _resolve_user_lang(message.from_user.id, _tg_lang(message))
        left = _free_left(user)

        active = await _get_active_sub(db, user.id)
        if active:
            await message.answer(
                msg("balance_active", lang, valid_until=active.valid_until.isoformat(), used=10 - left, total=10)
            )
        else:
            await message.answer(msg("balance_no_sub", lang, left=left, total=10, stars=_plan_price("year")))

@router.message(Command("language"))
async def choose_language(message: Message):
    if not await _ensure_access(message):
        return
    lang = await _resolve_user_lang(message.from_user.id, _tg_lang(message))
    await message.answer(msg("language_prompt", lang), reply_markup=_build_language_keyboard())

@router.message(Command("buy"))
async def handle_buy(message: Message):
    if not await _ensure_access(message):
        return
    lang = await _resolve_user_lang(message.from_user.id, _tg_lang(message))
    await message.answer(_t(lang, CHOOSE_PLAN_TEXT), reply_markup=_kb_buy(lang))

# ----------------- Смена языка (callback) ----------------- #
def _build_language_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    row: list[InlineKeyboardButton] = []
    for code, label in LANG_NAMES_WITH_FLAGS.items():
        row.append(InlineKeyboardButton(text=label, callback_data=f"lang:set:{code}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@router.callback_query(F.data.startswith("lang:set:"))
async def set_language_cbq(cq: CallbackQuery):
    try:
        await cq.answer()
    except Exception:
        pass

    code = cq.data.split(":", 2)[-1]
    if code not in LANG_NAMES_WITH_FLAGS:
        return

    async for db in get_db():
        user = await user_crud.get_by_telegram_id(db, cq.from_user.id)
        if not user:
            user = await user_crud.create(db, cq.from_user.id, cq.from_user.username, language=code)
        else:
            user.language = code
        await db.commit()

    await cq.message.answer(msg("language_set", code, lang_label=lang_label(code)))

# ----------------- Покупка подписки (callback) ----------------- #
@router.callback_query(F.data.startswith("buy:"))
async def cbq_buy_plan(cq: CallbackQuery):
    try:
        await cq.answer()
    except Exception:
        pass

    desired = cq.data.split(":", 1)[-1]
    if desired not in ("day", "month", "year"):
        return

    async for db in get_db():
        user = await user_crud.get_by_telegram_id(db, cq.from_user.id)
        if not user:
            user = await user_crud.create(
                db, cq.from_user.id, cq.from_user.username, language=_tg_lang(cq) or "en"
            )
            await db.commit()

        lang = _norm_lang(user.language or _tg_lang(cq) or "en")
        sub = await _get_active_sub(db, user.id)
        active_plan = _infer_plan_from_sub(sub) if sub else None

        # Новая логика допуска покупки
        if not _is_purchase_allowed(active_plan, desired):
            current_label = _plan_label_only(lang, active_plan) if active_plan else ""
            desired_label = _plan_label_only(lang, desired)
            date_str = sub.valid_until.isoformat() if sub else ""
            await cq.message.answer(_t(lang, BLOCK_LOWER_OR_EQUAL_TEXT,
                                       current=current_label, desired=desired_label, date=date_str))
            return

    await _send_invoice_for_plan(cq.message, desired, preferred_lang=None)

# ----------------- Основная логика сообщений ----------------- #
async def _ensure_access(message: Message) -> bool:
    username = (message.from_user.username if message.from_user else None)
    if settings.is_user_allowed(username):
        return True
    lang = _tg_lang(message)
    await message.answer(msg("access_denied", lang))
    return False

@router.message(F.content_type == "text")
async def handle_text(message: Message):
    # Доступ
    if not await _ensure_access(message):
        return

    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return

    key = f"tg:handled:{message.chat.id}:{message.message_id}"
    if not await mark_seen(key, ttl=1800):
        return  # дубликат апдейта — выходим

    lang_hint = _tg_lang(message) or "en"
    await message.answer(msg("thinking", lang=lang_hint))

    try:
        await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    except Exception:
        pass

    async for db in get_db():
        # Пользователь и язык
        user = await user_crud.get_by_telegram_id(db, message.from_user.id)
        if not user:
            user = await user_crud.create(
                db, message.from_user.id, message.from_user.username, language=lang_hint
            )
            await db.commit()
        lang = _norm_lang(user.language or lang_hint)

        # Лимиты free, если нет подписки
        if not await _has_active_sub(db, user.id) and _free_left(user) <= 0:
            await message.answer(
                msg(
                    "free_limit_reached",
                    lang,
                    used=int(user.free_descriptions_used or 0),
                    total=10,
                    stars=_plan_price("year"),
                ),
                reply_markup=ReplyKeyboardRemove(),
            )
            await _send_invoice_for_plan(message, "year", preferred_lang=None)
            return

        # Базовая валидация ввода (мультиязычно)
        if not has_any_letter(text):
            await message.answer(msg("need_title_and_author", lang))
            return
        letter_tokens = extract_letter_tokens(text)
        letters_total = sum(len(t) for t in letter_tokens)
        if HAS_CJK_RE.search(text):
            if letters_total < 2:
                await message.answer(msg("need_title_and_author", lang))
                return
        else:
            if len(letter_tokens) < 2 and letters_total < 4:
                await message.answer(msg("need_title_and_author", lang))
                return

        # ────────────────────────────────────────────────────────────────────
        # Поиск/парсинг с LLM-фолбэком (понизили порог уверенности LLM)
        # ────────────────────────────────────────────────────────────────────
        painting_id, author_id, parsed_title, parsed_author = await find_painting_and_author_any_lang(
            db, text, use_llm=True, min_conf=0.65
        )

        # Если LLM прислал заметку низкой уверенности — показываем её и выходим
        if isinstance(parsed_title, str) and parsed_title.startswith(LLM_NOTES_SENTINEL):
            note = parsed_title[len(LLM_NOTES_SENTINEL):].strip()
            if note:
                await message.answer(note)
                return

        # стало — блокируем только если LLM не дал оба поля
        if (
                not painting_id and not author_id
                and looks_like_naive_split(text, parsed_title, parsed_author)
                and not (parsed_title and parsed_author)  # <-- ключевая добавка
        ):
            await message.answer(msg("need_title_and_author", lang))
            return

        # 🚫 БОЛЬШЕ НЕ ОТСЕКАЕМ «наивное разрезание», если LLM уже дал поля
        # (раньше здесь часто срабатывал вывод "Нужно указать и название, и автора…")

        # ────────────────────────────────────────────────────────────────────
        # Готовая озвучка (если картина существует и есть аудио на нужном языке)
        # ────────────────────────────────────────────────────────────────────
        if painting_id:
            audio_stmt = (
                select(Audio.s3_path)
                .where(
                    and_(
                        Audio.painting_id == painting_id,
                        Audio.language == lang,
                        Audio.type == AudioType.DESCRIPTION,
                    )
                )
                .limit(1)
            )
            audio_path: str | None = (await db.execute(audio_stmt)).scalar()
            if audio_path:
                try:
                    await message.bot.send_chat_action(message.chat.id, ChatAction.UPLOAD_VOICE)
                except Exception:
                    pass
                audio_bytes = await download_from_s3(audio_path)
                await message.answer_voice(
                    BufferedInputFile(audio_bytes, filename=f"artivo_{painting_id}_{lang}.ogg"),
                    caption=msg("voice_ready", lang),
                )
                # free-счётчик только без активной подписки
                if not await _has_active_sub(db, user.id):
                    user.free_descriptions_used = int(user.free_descriptions_used or 0) + 1
                    await db.commit()
                return

            # Аудио нет — ставим задачу на генерацию описания+озвучки
            has_tr_stmt = select(exists().where(and_(
                PaintingTranslation.painting_id == painting_id,
                PaintingTranslation.language == lang
            )))
            (has_translation,) = (await db.execute(has_tr_stmt)).one()

            task_id = tid("gdaa", str(painting_id), lang)

            # if not await acquire_user_gen_lock(message.from_user.id, ttl=300):
            #     await message.answer(msg("user_gen_busy", lang))
            #     return

            logger.info(
                "queue generate_description_and_audio",
                extra={"extra": {"task_id": task_id, "painting_id": painting_id, "language": lang, "tg_user_id": message.from_user.id}},
            )
            generate_description_and_audio.apply_async(
                args=[painting_id, lang, message.from_user.id],
                task_id=task_id,
                ignore_result=True,
            )
            note = "" if has_translation else msg("tts_pending_note", lang)
            await message.answer(msg("tts_pending", lang, note=note))
            return

        # ────────────────────────────────────────────────────────────────────
        # Новая картина — используем LLM-распарсенные поля
        # ────────────────────────────────────────────────────────────────────
        safe_title = (parsed_title or "").strip()
        safe_author = (parsed_author or "").strip()

        # КРИТИЧЕСКОЕ ИЗМЕНЕНИЕ:
        # если LLM дал оба поля — создаём новую картину (не показываем need_title_and_author)
        if safe_title and safe_author:
            task_id = tid("gcnp", safe_title, safe_author, lang)
            logger.info(
                "queue generate_and_create_new_painting",
                extra={"extra": {"task_id": task_id, "title": safe_title, "author": safe_author, "language": lang, "tg_user_id": message.from_user.id}},
            )
            generate_and_create_new_painting.apply_async(
                args=[safe_title, safe_author, lang, message.from_user.id],
                task_id=task_id,
                ignore_result=True,
            )
            await message.answer(msg("new_request_ack", lang, title=safe_title, author=safe_author))
            return

        # Если до этого места дошли — информации всё ещё недостаточно
        await message.answer(msg("need_title_and_author", lang))
        return


# ----------------- Платежи ----------------- #
@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_q: PreCheckoutQuery, bot):
    try:
        await bot.answer_pre_checkout_query(pre_checkout_q.id, ok=True)
    except TelegramBadRequest as e:
        paylog.exception("pre_checkout_error", extra={"extra": {"err": str(e)}})

@router.message(F.successful_payment)
async def successful_payment_handler(message: Message):
    telegram_user_id = message.from_user.id
    trans = message.successful_payment
    stars = int(getattr(trans, "total_amount", 0) or 0)
    currency = getattr(trans, "currency", "XTR") or "XTR"
    payload = getattr(trans, "invoice_payload", "") or ""

    # payload: "user:{id}:{plan}:{amount}"
    plan = "year"
    try:
        parts = payload.split(":")
        if len(parts) >= 4:
            plan = parts[2]
    except Exception:
        plan = "year"

    days = PLAN_DAYS.get(plan, 365)

    paylog.info(
        "successful_payment",
        extra={
            "extra": {
                "tg_user_id": telegram_user_id,
                "provider_payment_charge_id": getattr(trans, "provider_payment_charge_id", None),
                "currency": currency,
                "amount": stars,
                "plan": plan,
                "days": days,
            }
        },
    )

    async for db in get_db():
        user = await user_crud.get_by_telegram_id(db, telegram_user_id)
        if not user:
            user = await user_crud.create(
                db, telegram_user_id, message.from_user.username, language=_tg_lang(message) or "en"
            )
            await db.commit()

        today = date.today()
        sub = await _get_active_sub(db, user.id)

        if sub:
            sub.valid_until = sub.valid_until + timedelta(days=days)
            sub.type = plan
        else:
            sub = Subscription(user_id=user.id, type=plan, valid_until=today + timedelta(days=days))
            db.add(sub)
        await db.commit()

        # Сохраняем покупку
        purchase = Purchase(
            user_id=user.id,
            telegram_payload=payload,
            currency=currency,
            stars_amount=stars,
            duration_days=days,
            telegram_payment_charge_id=getattr(trans, "telegram_payment_charge_id", None),
            provider_payment_charge_id=getattr(trans, "provider_payment_charge_id", None),
        )
        db.add(purchase)
        await db.commit()

        lang = _norm_lang(user.language or _tg_lang(message) or "en")
        await message.answer(msg("payment_success", lang))

# ----------------- Ошибки ----------------- #
@router.errors()
async def errors_handler(event: ErrorEvent):
    # event.update  -> Update
    # event.exception -> Exception
    # event.router / event.handle / event.middleware_data тоже доступны
    logger.exception("Unhandled bot error", exc_info=event.exception)
    # В v3 возвращаемое значение не используется; ничего не возвращаем

# ----------------- Регистрация ----------------- #
def register_handlers(dp):
    if getattr(dp, "_artivo_handlers_registered", False):
        return
    dp.include_router(router)
    dp._artivo_handlers_registered = True
