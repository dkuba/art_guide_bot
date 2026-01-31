# app/core/config.py
"""
Конфигурация приложения через переменные окружения.
Адаптирована для Yandex SpeechKit TTS (см. app/services/tts/tts.py).
"""
import json

from pydantic import Extra
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # --- Языки, которые мы поддерживаем в продукте ---
    SUPPORTED_LANGS: set[str] = {"ru", "en", "fr", "de"}

    # --- База данных ---
    DATABASE_URL: str
    ALEMBIC_DATABASE_URL: str

    # --- Telegram-бот ---
    TG_BOT_TOKEN: str
    TG_USE_WEBHOOK: bool = True
    TG_WEBHOOK_URL: str = ""
    TG_WEBHOOK_SECRET: str

    # --- Доступ к боту по username ---
    TG_ALLOW_ALL_USERS: bool = False  # если True — бот доступен всем
    TG_ALLOWED_USERNAMES: str | None = None  # список username через запятую/пробел (с @ или без)

    # --- Celery / Redis ---
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    REDIS_DEDUP_URL: str = ""

    # --- API токен бэкенда ---
    API_TOKEN: str

    # --- Cookie settings ---
    COOKIE_SECURE: bool = False  # True в продакшене с HTTPS
    COOKIE_MAX_AGE: int = 3600 * 8  # 8 часов

    # --- S3 storage (AWS S3 / MinIO-совместимые) ---
    # Базовые
    S3_ENDPOINT_URL: str | None = None  # напр. "https://s3.amazonaws.com" или "http://minio:9000"
    S3_REGION_NAME: str | None = "ru-7"
    S3_BUCKET: str  # целевой бакет, напр. "artivo-media"

    # Доступ
    S3_ACCESS_KEY_ID: str
    S3_SECRET_ACCESS_KEY: str

    # Поведение клиента
    S3_USE_SSL: bool | None = None  # если None — определяется по схеме endpoint'а
    S3_ADDRESSING_STYLE: str | None = None  # "path" или "virtual" (если None — по умолчанию boto3)
    S3_VERIFY_SSL: bool = True  # выключайте для дев-окружений с self-signed

    # --- Yandex SpeechKit TTS ---
    # Используется API-ключ (Api-Key), а НЕ IAM-токен.
    SPEECHKIT_API_KEY: str | None = None

    # Эндпоинт v3 UtteranceSynthesis (по умолчанию официальный)
    SPEECHKIT_TTS_ENDPOINT: str = "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"

    # Роль/эмоция голоса (опционально, может быть None)
    # Например "neutral", "good", "evil" и т.п. — см. доку SpeechKit.
    SPEECHKIT_VOICE_ROLE: str | None = None

    # Скорость речи (опционально), множитель: 1.0 — норм, 0.9 — чуть медленнее и т.п.
    SPEECHKIT_SPEED: float | None = None

    # Режим unsafeMode (опционально) — для более длинных/свободных текстов.
    SPEECHKIT_UNSAFE_MODE: bool = False

    # JSON-карта язык -> голос SpeechKit
    # Пример значения:
    # {"ru": "ermil", "en": "lea", "fr": "jane", "de": "markus"}
    SPEECHKIT_VOICE_MAP_JSON: str | None = None

    # Дефолтный голос, если в карте нет подходящего ключа
    SPEECHKIT_DEFAULT_VOICE: str | None = None

    # --- Purchasing config ---
    STARS_PRICE_DAY: int = 350
    STARS_PRICE_MONTH: int = 600
    STARS_PRICE_YEAR: int = 2000
    SUBSCRIPTION_YEAR_DAYS: int = 365

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = Extra.allow

    # --- Утилита для чтения JSON-карты голосов SpeechKit ---
    def voice_for_lang(self, lang: str) -> str | None:
        """
        Возвращает имя голоса для указанного языка.

        Логика:
        1) Берём SPEECHKIT_VOICE_MAP_JSON, парсим как dict.
        2) Нормализуем язык вида "ru-RU" → "ru" и ищем в мапе.
        3) Если не найдено — возвращаем SPEECHKIT_DEFAULT_VOICE.
        """
        data = None

        if self.SPEECHKIT_VOICE_MAP_JSON:
            try:
                data = json.loads(self.SPEECHKIT_VOICE_MAP_JSON)
            except Exception:
                data = None

        if isinstance(data, dict):
            # нормализуем ключи вида "ru-RU" → "ru"
            lang_key = (lang or "").lower().split("-")[0]
            if lang_key in data:
                return data.get(lang_key)

        # Фоллбек — дефолтный голос (может быть None, тогда tts.py бросит TTSError)
        return self.SPEECHKIT_DEFAULT_VOICE

    # --- Доступ по username ---
    def allowed_usernames(self) -> set[str]:
        raw = self.TG_ALLOWED_USERNAMES or ""
        items = [
            s.strip().lstrip("@").lower()
            for s in raw.replace(",", " ").split()
            if s.strip()
        ]
        return set(items)

    def is_user_allowed(self, username: str | None) -> bool:
        if self.TG_ALLOW_ALL_USERS:
            return True
        if not username:
            return False
        return username.lower().lstrip("@") in self.allowed_usernames()


settings = Settings()
