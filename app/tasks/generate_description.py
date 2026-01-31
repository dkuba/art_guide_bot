# app/tasks/generate_description.py
"""
Celery-задачи (СИНХРОННО):
- генерация описания (LLM),
- генерация озвучки (TTS),
- загрузка в S3,
- работа с БД через sync SQLAlchemy (psycopg2),
- отправка pending-уведомлений в Telegram через requests (голосовое сообщение .ogg/opus).

Доработка:
- LLM как источник переводов (parse_user_query_multi) вызывается ТОЛЬКО если в БД отсутствуют
  какие-то переводы имени автора или названия картины из набора settings.SUPPORTED_LANGS.
- Если все переводы уже присутствуют, LLM для обогащения переводов не используется.

Важно:
- Для вызова async-сервисов используется один постоянный event loop в отдельном потоке.
  Это исключает ошибку RuntimeError('Event loop is closed').
"""

from __future__ import annotations

from datetime import date
import atexit
import io
import logging
import os
import threading
import uuid
from typing import Optional, Iterable, Dict, Set

import requests
from celery import shared_task
from sqlalchemy import and_, create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker, selectinload

# конфиг
from app.core.config import settings
# модели
from app.models.audio import Audio, AudioType
from app.models.author import Author
from app.models.user import User
from app.models.author_translation import AuthorTranslation
from app.models.painting import Painting
from app.models.painting_translation import PaintingTranslation
from app.models.pending_notification import (NotificationStatus,
                                             PendingNotification)
# наши async-сервисы — вызываем из sync-контекста через _run_async
from app.services.llm.description import \
    get_artwork_description as generate_description_async
from app.services.llm.description import \
    get_final_artwork_description as generate_final_description_async

from app.services.s3 import download_from_s3 as download_from_s3_async
from app.services.s3 import upload_to_s3 as upload_to_s3_async
from app.services.tts.tts import synthesize_speech as synthesize_speech_async

from app.bot.messages import msg

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

TELEGRAM_BOT_TOKEN = os.getenv("TG_BOT_TOKEN") or getattr(settings, "TG_BOT_TOKEN", None)
if not TELEGRAM_BOT_TOKEN:
    logger.warning("TG_BOT_TOKEN не задан! Отправка уведомлений в Telegram работать не будет.")

# ---------- БД: sync engine/session ----------

def _to_sync_dsn(dsn: str) -> str:
    # postgres async -> sync
    if dsn.startswith("postgresql+asyncpg://"):
        return "postgresql+psycopg2://" + dsn.split("postgresql+asyncpg://", 1)[1]
    # sqlite async -> sync
    if dsn.startswith("sqlite+aiosqlite://"):
        return "sqlite://" + dsn.split("sqlite+aiosqlite://", 1)[1]
    # postgresql:// и sqlite:// — уже sync
    return dsn


SYNC_DATABASE_URL = _to_sync_dsn(getattr(settings, "DATABASE_URL"))
engine: Engine = create_engine(SYNC_DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

# ---------- Фоновый event loop (ЕДИНЫЙ на процесс воркера) ----------

# Используем один постоянный event loop в отдельном потоке,
# чтобы исключить закрытие цикла между async-вызовами.
# Это устраняет RuntimeError('Event loop is closed') от httpx/anyio при aclose().
import asyncio

_loop_lock = threading.Lock()
_loop: asyncio.AbstractEventLoop | None = None
_loop_thread: threading.Thread | None = None


def _ensure_loop() -> asyncio.AbstractEventLoop:
    global _loop, _loop_thread
    if _loop and _loop.is_running():
        return _loop

    with _loop_lock:
        if _loop and _loop.is_running():
            return _loop

        loop = asyncio.new_event_loop()

        def _runner():
            asyncio.set_event_loop(loop)
            loop.run_forever()

        t = threading.Thread(target=_runner, name="artivo-async-loop", daemon=True)
        t.start()

        _loop = loop
        _loop_thread = t
        return _loop


def _run_async(coro):
    """
    Безопасно выполнить корутину из sync-контекста на стабильном event loop'е в отдельном потоке.
    Не использовать asyncio.run — цикл не закрывается после каждого вызова.
    """
    loop = _ensure_loop()
    try:
        fut = asyncio.run_coroutine_threadsafe(coro, loop)
        return fut.result()  # блокируемся синхронно до результата/исключения
    except Exception:
        # Логируем в вызывающем потоке, чтобы стек был виден в celery логах
        logger.exception("Async call failed")
        raise


@atexit.register
def _shutdown_loop():
    """Корректное завершение фонового цикла при остановке процесса воркера."""
    global _loop, _loop_thread
    if _loop and _loop.is_running():
        try:
            _loop.call_soon_threadsafe(_loop.stop)
        except Exception:
            pass
    if _loop_thread and _loop_thread.is_alive():
        _loop_thread.join(timeout=5.0)
    _loop = None
    _loop_thread = None

# ---------- Хелперы ----------

def _notify_user_error(telegram_user_id: int | None, text: str):
    if not telegram_user_id:
        return
    if not TELEGRAM_BOT_TOKEN:
        logger.warning("TG_BOT_TOKEN не задан — не можем уведомить пользователя об ошибке.")
        return
    try:
        _tg_send_message_sync(TELEGRAM_BOT_TOKEN, telegram_user_id, text)
    except Exception:
        logger.exception("Failed to send error message to user via Telegram")


def _tg_send_message_sync(token: str, chat_id: int, text: str, timeout: float = 20.0):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    r = requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _tg_send_voice_sync(
    token: str,
    chat_id: int,
    filename: str,
    file_bytes: bytes,
    caption: str | None = None,
    timeout: float = 60.0,
):
    """
    Отправка голосового сообщения (voice) в Telegram.
    Требуется контейнер с OGG/OPUS.
    """
    url = f"https://api.telegram.org/bot{token}/sendVoice"
    files = {
        # Поле должно называться "voice"
        "voice": (filename, io.BytesIO(file_bytes), "audio/ogg"),
    }
    data = {"chat_id": str(chat_id)}
    if caption:
        data["caption"] = caption
    r = requests.post(url, data=data, files=files, timeout=timeout)
    r.raise_for_status()
    return r.json()

# ───────────────────────────── Entity linking / UPSERT ─────────────────────────────

def _find_author_by_any_name_sync(db: Session, names: dict[str, Optional[str]]) -> Optional[Author]:
    """
    Ищем автора по ЛЮБОМУ из предложенных имён (ru/en/fr/de/romanized).
    Простой exact-match по переводам; fuzzy можно добавить при необходимости.
    """
    vals = [v.strip() for v in (names.get("ru"), names.get("en"), names.get("fr"), names.get("de"), names.get("romanized")) if v]
    if not vals:
        return None
    row = (
        db.execute(
            select(AuthorTranslation)
            .where(AuthorTranslation.name.in_(vals))
            .limit(1)
        )
        .scalars()
        .first()
    )
    return db.get(Author, row.author_id) if row else None


def _upsert_author_translations_sync(db: Session, author_id: int, names: dict[str, Optional[str]]) -> None:
    for lang in ("ru", "en", "fr", "de"):
        name = (names.get(lang) or "").strip()
        if not name:
            continue
        tr = (
            db.execute(
                select(AuthorTranslation).where(
                    and_(AuthorTranslation.author_id == author_id, AuthorTranslation.language == lang)
                )
            )
            ).scalars().first()
        if tr:
            if tr.name != name:
                tr.name = name
        else:
            db.add(AuthorTranslation(author_id=author_id, language=lang, name=name))
    db.commit()


def _find_painting_by_any_title_sync(db: Session, author_id: int, titles: dict[str, Optional[str]]) -> Optional[Painting]:
    """
    Ищем картину ЭТОГО автора по любому известному названию (ru/en/fr/de).
    """
    vals = [v.strip() for v in (titles.get("ru"), titles.get("en"), titles.get("fr"), titles.get("de")) if v]
    if not vals:
        return None
    q = (
        select(Painting)
        .join(PaintingTranslation, PaintingTranslation.painting_id == Painting.id)
        .where(and_(Painting.author_id == author_id, PaintingTranslation.title.in_(vals)))
        .limit(1)
    )
    row = (db.execute(q)).scalars().first()
    return row


def _upsert_painting_title_translations_sync(db: Session, painting_id: int, titles: dict[str, Optional[str]]) -> None:
    for lang in ("ru", "en", "fr", "de"):
        title = (titles.get(lang) or "").strip()
        if not title:
            continue
        tr = (
            db.execute(
                select(PaintingTranslation).where(
                    and_(PaintingTranslation.painting_id == painting_id, PaintingTranslation.language == lang)
                )
            )
            ).scalars().first()
        if tr:
            if tr.title != title:
                tr.title = title
        else:
            db.add(PaintingTranslation(
                painting_id=painting_id,
                language=lang,
                title=title,
                description=None,  # лениво: описание заполним по запросу языка
            ))
    db.commit()

# ---------- Новый блок: проверка полноты переводов и вызов LLM ТОЛЬКО при нехватке ----------

def _required_langs() -> Set[str]:
    # Берём SUPPORTED_LANGS из настроек; ограничиваемся ru/en/fr/de, если вдруг там что-то ещё
    langs = set(getattr(settings, "SUPPORTED_LANGS", {"ru", "en", "fr", "de"}))
    # Мы работаем с этим квартетом во всей системе — остальные игнорируем
    return {l for l in langs if l in {"ru", "en", "fr", "de"}}

def _missing_painting_langs_sync(db: Session, painting_id: int) -> Set[str]:
    req = _required_langs()
    rows = (
        db.execute(
            select(PaintingTranslation.language, PaintingTranslation.title)
            .where(PaintingTranslation.painting_id == painting_id)
        )
    ).all()
    have = {lang for (lang, title) in rows if (lang in req and (title or "").strip())}
    return req - have

def _missing_author_langs_sync(db: Session, author_id: Optional[int]) -> Set[str]:
    if not author_id:
        return set()
    req = _required_langs()
    rows = (
        db.execute(
            select(AuthorTranslation.language, AuthorTranslation.name)
            .where(AuthorTranslation.author_id == author_id)
        )
    ).all()
    have = {lang for (lang, name) in rows if (lang in req and (name or "").strip())}
    return req - have

def _filter_lang_dict(src: Dict[str, Optional[str]], wanted: Iterable[str]) -> Dict[str, Optional[str]]:
    want = set(wanted)
    return {k: v for k, v in (src or {}).items() if k in want and v and v.strip()}

def _ensure_multilang_translations_if_missing_sync(
    db: Session,
    *,
    painting: Painting,
    base_title_hint: Optional[str],
    author_name_hint: Optional[str]
) -> None:
    """
    Проверяет наличие переводов имени автора и названия картины для всех обязательных языков.
    Вызывает LLM ТОЛЬКО если чего-то не хватает. Записывает только недостающие языки.
    """
    need_titles = _missing_painting_langs_sync(db, painting.id)
    need_author  = _missing_author_langs_sync(db, painting.author_id)

    if not need_titles and not need_author:
        return  # всё уже есть — LLM не нужен

    # Собираем базовые подсказки для LLM
    any_title = (
        db.execute(
            select(PaintingTranslation.title)
            .where(PaintingTranslation.painting_id == painting.id)
        )
    ).scalars().first()
    base_title = (any_title or base_title_hint or "Unknown").strip()
    base_author = (author_name_hint or "").strip()

    try:
        from app.services.llm.openai_provider import OpenAIProvider
        provider = OpenAIProvider()
        prompt_text = f"{base_title} {base_author}".strip()
        parsed, conf, err = _run_async(provider.parse_user_query_multi(prompt_text))
        if not parsed:
            return

        titles_all = parsed.painting_titles().model_dump()
        names_all  = parsed.author_names().model_dump()

        if need_titles:
            _upsert_painting_title_translations_sync(db, painting.id, _filter_lang_dict(titles_all, need_titles))

        if need_author and painting.author_id:
            _upsert_author_translations_sync(db, painting.author_id, _filter_lang_dict(names_all, need_author))

    except Exception:
        # Не мешаем пользовательскому потоку — просто пропускаем заполнение переводов
        logger.info("LLM multi-lang enrichment skipped due to error", exc_info=True)

# ---------- Celery tasks (sync) ----------

@shared_task(name="generate_description_and_audio")
def generate_description_and_audio(painting_id: int, language: str, telegram_user_id: int | None = None):
    """
    Для уже существующей картины: обеспечить перевод и озвучку.
    LLM для переводов вызывается ТОЛЬКО если каких-то переводов (ru/en/fr/de) не хватает.
    """
    from app.services.dedube import release_user_gen_lock, acquire_user_gen_lock

    acquired_user_lock = False
    try:
        # Грубая защита на случай прямого запуска задачи без бота:
        if telegram_user_id is not None:
            try:
                acquired_user_lock = _run_async(acquire_user_gen_lock(telegram_user_id, ttl=1800)) is True
                if not acquired_user_lock:
                    # У пользователя уже есть активная генерация — выходим мягко.
                    logger.info(
                        "Skip task: user already has active generation",
                        extra={"extra": {"telegram_user_id": telegram_user_id, "painting_id": painting_id,
                                         "language": language}},
                    )
                    _notify_user_error(telegram_user_id, msg("user_gen_busy", language))
                    return
            except Exception:
                # Не блокируем выполнение при сбое Redis — просто продолжаем без лока
                logger.warning("Failed to acquire user lock; proceeding without it.", exc_info=True)

        with SessionLocal() as db:
            painting = db.get(Painting, painting_id)
            if not painting:
                logger.warning(f"Painting id={painting_id} not found")
                return

            # имя автора на нужном языке (если есть)
            author_name: Optional[str] = None
            if painting.author_id:
                author_tr = (
                    db.execute(
                        select(AuthorTranslation).where(
                            and_(
                                AuthorTranslation.author_id == painting.author_id,
                                AuthorTranslation.language == language,
                            )
                        )
                    )
                    .scalars()
                    .first()
                )
                if author_tr:
                    author_name = author_tr.name

            # ► Добиваем только недостающие переводы (автор/картина)
            _ensure_multilang_translations_if_missing_sync(
                db,
                painting=painting,
                base_title_hint=None,
                author_name_hint=author_name,
            )

            # Гарантируем перевод и описание на запрошенном языке
            _ensure_painting_translation_sync(
                db,
                painting_id=painting_id,
                language=language,
                title_hint=None,
                author_name=author_name,
            )

            # Гарантируем озвучку на запрошенном языке
            try:
                _ensure_audio_sync(db, painting_id=painting_id, language=language)
            except Exception as e:
                logger.exception("TTS failed in generate_description_and_audio: %s", e)
                if telegram_user_id:
                    _notify_user_error(telegram_user_id, msg("unknown_error", language))
                return  # не создаём pending и не шлём «готово»

            # pending пользователю
            if telegram_user_id:
                _create_pending_sync(db, telegram_user_id, painting_id, language)

        # рассылка — отдельной таской
        send_pending_notifications_for_painting.delay(painting_id, language)

    finally:
        # Снимаем лок только если именно эта задача его ставила
        if telegram_user_id and acquired_user_lock:
            try:
                _run_async(release_user_gen_lock(telegram_user_id))
            except Exception:
                # не мешаем основному потоку
                pass


def _ensure_painting_translation_sync(
    db: Session,
    painting_id: int,
    language: str,
    title_hint: Optional[str],
    author_name: Optional[str],
) -> PaintingTranslation:
    """
    Гарантирует наличие записи перевода на нужном языке и создаёт описание при его отсутствии.
    это делает _ensure_multilang_translations_if_missing_sync(), которая вызывается отдельно и только при нехватке переводов.
    """
    tr = (
        db.execute(
            select(PaintingTranslation).where(
                and_(
                    PaintingTranslation.painting_id == painting_id,
                    PaintingTranslation.language == language,
                )
            )
        )
        .scalars()
        .first()
    )
    if tr and tr.description:
        return tr

    # гарантируем наличие записи для нужного языка
    if not tr:
        # fallback на любой существующий title
        any_title = (
            db.execute(
                select(PaintingTranslation.title).where(PaintingTranslation.painting_id == painting_id)
            )
            ).scalars().first()
        base_title = any_title or title_hint or "Unknown"
        tr = PaintingTranslation(
            painting_id=painting_id,
            language=language,
            title=base_title,
            description=None,
        )
        db.add(tr)
        db.commit()
        db.refresh(tr)

    # заполняем описание на нужном языке, если отсутствует
    if not tr.description:
        description = _run_async(generate_description_async(tr.title, author_name or "", language))
        # description = _run_async(generate_final_description_async(tr.title, author_name or "", language, description))
        tr.description = description
        db.commit()
        db.refresh(tr)

    return tr


def _ensure_audio_sync(db: Session, painting_id: int, language: str) -> Audio:
    audio = (
        db.execute(
            select(Audio).where(
                and_(
                    Audio.painting_id == painting_id,
                    Audio.language == language,
                    Audio.type == AudioType.DESCRIPTION,
                )
            )
        )
        .scalars()
        .first()
    )
    if audio:
        return audio

    tr = (
        db.execute(
            select(PaintingTranslation).where(
                and_(
                    PaintingTranslation.painting_id == painting_id,
                    PaintingTranslation.language == language,
                )
            )
        )
        )
    tr = tr.scalars().first()
    if not tr or not tr.description:
        raise RuntimeError(
            f"Нет описания для painting_id={painting_id}, language={language} — озвучку сгенерировать нельзя"
        )

    audio_bytes = _run_async(synthesize_speech_async(tr.description, language))
    s3_key = f"audio/paintings/{painting_id}/{language}/{uuid.uuid4().hex}.ogg"
    _run_async(upload_to_s3_async(audio_bytes, s3_key))

    try:
        audio = Audio(
            painting_id=painting_id,
            language=language,
            s3_path=s3_key,
            type=AudioType.DESCRIPTION,
        )
        db.add(audio)
        db.commit()
        return audio
    except IntegrityError:
        db.rollback()
        existing = (
            db.execute(
                select(Audio).where(
                    and_(
                        Audio.painting_id == painting_id,
                        Audio.language == language,
                        Audio.type == AudioType.DESCRIPTION,
                    )
                )
            )
            .scalars()
            .first()
        )
        if existing:
            return existing
        raise


def _create_pending_sync(db: Session, telegram_user_id: int, painting_id: int, language: str):
    pn = PendingNotification(
        telegram_user_id=telegram_user_id,
        painting_id=painting_id,
        language=language,
        status=NotificationStatus.pending,
    )
    try:
        db.add(pn)
        db.commit()
        return pn
    except IntegrityError:
        db.rollback()
        existing = (
            db.execute(
                select(PendingNotification).where(
                    and_(
                        PendingNotification.telegram_user_id == telegram_user_id,
                        PendingNotification.painting_id == painting_id,
                        PendingNotification.language == language,
                    )
                )
            )
        ).scalars().first()
        if not existing:
            raise
        if existing.status != NotificationStatus.pending:
            existing.status = NotificationStatus.pending
            db.commit()
        return existing


@shared_task(name="generate_and_create_new_painting")
def generate_and_create_new_painting(
    title: str, author_name: str, language: str, telegram_user_id: int | None = None
):
    """
    Полный цикл создания НОВОЙ картины:
    - мультиязычный парсинг (если возможен) и UPSERT всех переводов имён/названий,
    - описание + TTS только на запрошенном языке.
    В этом сценарии переводов еще нет — LLM корректно используется.
    """
    from app.services.dedube import release_user_gen_lock, acquire_user_gen_lock

    acquired_user_lock = False
    try:
        # Грубая защита на случай прямого запуска задачи без предварительной проверки в боте
        if telegram_user_id is not None:
            try:
                acquired_user_lock = _run_async(acquire_user_gen_lock(telegram_user_id, ttl=300)) is True
                if not acquired_user_lock:
                    logger.info(
                        "Skip task (new painting): user already has active generation",
                        extra={"extra": {"telegram_user_id": telegram_user_id, "title": title, "author": author_name,
                                         "language": language}},
                    )
                    _notify_user_error(telegram_user_id, msg("user_gen_busy", language))
                    return
            except Exception:
                logger.warning("Failed to acquire user lock (new painting); proceeding without it.", exc_info=True)

        with SessionLocal() as db:
            # --- 1) Найти/создать автора ---
            author_id: Optional[int] = None

            # Пытаемся найти по переводу имени автора на нужном языке
            existing_author_tr = (
                db.execute(
                    select(AuthorTranslation).where(
                        and_(
                            AuthorTranslation.language == language,
                            AuthorTranslation.name == author_name,
                        )
                    )
                )
                .scalars()
                .first()
            )
            if existing_author_tr:
                author_id = existing_author_tr.author_id
            else:
                # Если перевода нет — пробуем найти автора по любому переводу (на случай иного языка)
                any_author_tr = (
                    db.execute(
                        select(AuthorTranslation).where(AuthorTranslation.name == author_name)
                    )
                    .scalars()
                    .first()
                )
                if any_author_tr:
                    author_id = any_author_tr.author_id

            if author_id is None:
                # Создаем нового автора и добавляем перевод на запрошенном языке
                new_author = Author()
                db.add(new_author)
                db.flush()  # получаем id без полного коммита
                db.add(AuthorTranslation(author_id=new_author.id, language=language, name=author_name))
                db.commit()
                author_id = new_author.id
            else:
                # Убедимся, что есть перевод на нужном языке (если нет — создадим)
                existing_lang_tr = (
                    db.execute(
                        select(AuthorTranslation).where(
                            and_(
                                AuthorTranslation.author_id == author_id,
                                AuthorTranslation.language == language,
                            )
                        )
                    )
                    .scalars()
                    .first()
                )
                if not existing_lang_tr:
                    db.add(AuthorTranslation(author_id=author_id, language=language, name=author_name))
                    db.commit()

            # --- 2) Найти/создать картину ---
            painting: Optional[Painting] = None

            # Сначала ищем картину по переводу названия на нужном языке и автору (если есть)
            existing_pt = (
                db.execute(
                    select(PaintingTranslation)
                    .join(Painting, PaintingTranslation.painting_id == Painting.id)
                    .where(
                        and_(
                            PaintingTranslation.language == language,
                            PaintingTranslation.title == title,
                            Painting.author_id == author_id,
                        )
                    )
                )
                .scalars()
                .first()
            )
            if existing_pt:
                painting = db.get(Painting, existing_pt.painting_id)

            if painting is None:
                # Создаём новую картину
                painting = Painting(author_id=author_id)
                db.add(painting)
                db.flush()
                # Создаём перевод названия на запрошенном языке
                db.add(
                    PaintingTranslation(
                        painting_id=painting.id,
                        language=language,
                        title=title,
                        description=None,  # заполнится генератором описаний
                    )
                )
                try:
                    db.commit()
                except IntegrityError:
                    db.rollback()
                    # Повторно получим, если параллельно уже создали
                    existing_pt = (
                        db.execute(
                            select(PaintingTranslation)
                            .join(Painting, PaintingTranslation.painting_id == Painting.id)
                            .where(
                                and_(
                                    PaintingTranslation.language == language,
                                    PaintingTranslation.title == title,
                                    Painting.author_id == author_id,
                                )
                            )
                        )
                        .scalars()
                        .first()
                    )
                    if existing_pt:
                        painting = db.get(Painting, existing_pt.painting_id)
                    else:
                        raise

            # --- 3) Добиваем переводы (многоязычие) и гарантируем описание/перевод на нужном языке ---
            # Подсказка имени автора на языке запроса (если есть)
            author_name_hint = (
                db.execute(
                    select(AuthorTranslation).where(
                        and_(
                            AuthorTranslation.author_id == author_id,
                            AuthorTranslation.language == language,
                        )
                    )
                )
                .scalars()
                .first()
            )
            author_name_hint_val = author_name_hint.name if author_name_hint else None

            _ensure_multilang_translations_if_missing_sync(
                db,
                painting=painting,
                base_title_hint=title,
                author_name_hint=author_name_hint_val,
            )

            _ensure_painting_translation_sync(
                db,
                painting_id=painting.id,
                language=language,
                title_hint=title,
                author_name=author_name_hint_val,
            )

            # --- 4) Генерация/гарантия озвучки ---
            try:
                _ensure_audio_sync(db, painting_id=painting.id, language=language)
            except Exception as e:
                logger.exception("TTS failed in generate_and_create_new_painting: %s", e)
                if telegram_user_id:
                    _notify_user_error(telegram_user_id, msg("unknown_error", language))
                # Разлочим пользователя и завершим без постановки pending/уведомления
                if telegram_user_id and acquired_user_lock:
                    try:
                        _run_async(release_user_gen_lock(telegram_user_id))
                    except Exception:
                        pass
                return

            # --- 5) Поставим pending-уведомление пользователю ---
            if telegram_user_id:
                _create_pending_sync(db, telegram_user_id, painting.id, language)

        # --- 6) Отправим уведомления (отдельной таской) ---
        send_pending_notifications_for_painting.delay(painting.id, language)

    finally:
        # Снимаем лок только если именно эта задача его ставила
        if telegram_user_id and acquired_user_lock:
            try:
                _run_async(release_user_gen_lock(telegram_user_id))
            except Exception:
                # не мешаем основному потоку завершиться
                pass


@shared_task(name="send_pending_notifications_for_painting")
def send_pending_notifications_for_painting(painting_id: int, language: str):
    """
    Рассылка уведомлений всем, у кого статус pending для данной картины и языка.
    Отправляем реальный .ogg-файл как voice (sendVoice).
    """
    if not TELEGRAM_BOT_TOKEN:
        logger.warning("TG_BOT_TOKEN не задан — рассылка пропущена.")
        return

    with SessionLocal() as db:
        audio = (
            db.execute(
                select(Audio).where(
                    and_(
                        Audio.painting_id == painting_id,
                        Audio.language == language,
                        Audio.type == AudioType.DESCRIPTION,
                    )
                )
            )
            .scalars()
            .first()
        )
        if not audio:
            logger.info(f"No audio yet for painting_id={painting_id} lang={language}")
            return

        notifs = _get_pending_for_painting_sync(db, painting_id, language)
        if not notifs:
            logger.info(f"No pending notifications for painting_id={painting_id} lang={language}")
            return

        lang = (language or "en").lower()

        try:
            audio_bytes = _run_async(download_from_s3_async(audio.s3_path))
            filename = f"painting_{painting_id}_{language}.ogg"
        except Exception as e:
            logger.exception(f"Failed to download audio from S3 ({audio.s3_path}): {e}")
            for n in notifs:
                try:
                    _tg_send_message_sync(
                        TELEGRAM_BOT_TOKEN,
                        n.telegram_user_id,
                        msg("voice_send_error", lang),
                    )
                    _mark_notified_sync(db, n.id)
                except Exception:
                    logger.exception(f"Fallback text send failed for chat {n.telegram_user_id}")
            return

        for n in notifs:
            try:
                _tg_send_voice_sync(
                    TELEGRAM_BOT_TOKEN,
                    n.telegram_user_id,
                    filename=filename,
                    file_bytes=audio_bytes,
                    caption=msg("voice_ready", lang),
                )

                # ⬇️ Учитываем бесплатное использование, если нет активной подписки
                try:
                    user_row = (
                        db.execute(
                            select(User)
                            .options(selectinload(User.subscription))
                            .where(User.telegram_id == n.telegram_user_id)
                        )
                    ).scalars().first()
                    if user_row:
                        sub = getattr(user_row, "subscription", None)
                        is_active = bool(sub and sub.valid_until and sub.valid_until >= date.today())
                        if not is_active:
                            current = int(getattr(user_row, "free_descriptions_used", 0) or 0)
                            if current < 10:
                                user_row.free_descriptions_used = current + 1
                                db.commit()
                except Exception:
                    logger.exception("Failed to increment free_descriptions_used")

                _mark_notified_sync(db, n.id)
            except requests.HTTPError as e:
                logger.exception(f"Telegram sendVoice failed for chat {n.telegram_user_id}: {e}")
            except Exception as e:
                logger.exception(f"Unexpected error sending voice to {n.telegram_user_id}: {e}")


def _get_pending_for_painting_sync(db: Session, painting_id: int, language: str):
    return ((
        db.execute(
            select(PendingNotification).where(
                and_(
                    PendingNotification.painting_id == painting_id,
                    PendingNotification.language == language,
                    PendingNotification.status == NotificationStatus.pending,
                )
            )
        )
        ).scalars()).all()


def _mark_notified_sync(db: Session, notif_id: int):
    pn = db.get(PendingNotification, notif_id)
    if pn:
        pn.status = NotificationStatus.notified
        db.commit()
