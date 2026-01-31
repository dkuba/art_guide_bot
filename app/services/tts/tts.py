# app/services/tts/tts.py
"""
Реальный TTS через Yandex SpeechKit API v3 (REST).
Возвращает OGG (audio/ogg, OGG_OPUS) байты, готовые для отправки/загрузки в S3/Telegram voice.

Особенности:
- Используется API-ключ сервисного аккаунта (Api-Key), а НЕ IAM-токен.
- В каждый запрос передаём: Authorization: Api-Key <API_KEY>.
- folder_id при API key указывать не нужно (берётся из сервисного аккаунта).
- Длинные тексты автоматически режутся на части, чтобы не ловить ошибку "Too long text".

Требуемые настройки в `settings` (см. app/core/config.py):
- SPEECHKIT_API_KEY: str | None
- SPEECHKIT_TTS_ENDPOINT: str = "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"
- SPEECHKIT_VOICE_ROLE: str | None
- SPEECHKIT_SPEED: float | None
- SPEECHKIT_UNSAFE_MODE: bool
- voice_for_lang(lang: str) -> str | None
  (должна возвращать имя голоса SpeechKit, например "ermil", "marina", "lea" и т.п.)
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any, Dict, List

import httpx

from app.core.config import settings


class TTSError(RuntimeError):
    """Ошибка при работе с TTS."""
    pass


def _voice_for_language(language: str | None) -> str:
    """
    Возвращает имя голоса SpeechKit для указанного языка
    через существующую мапу settings.voice_for_lang.
    """
    voice = settings.voice_for_lang((language or "").lower())
    if not voice:
        raise TTSError(
            "Не найден голос для языка. "
            "Проверьте настройки voice_for_lang / SPEECHKIT_VOICE_MAP_JSON / SPEECHKIT_DEFAULT_VOICE."
        )
    return voice


def _split_text_into_chunks(text: str, max_len: int = 4800) -> List[str]:
    """
    Разбивает длинный текст на куски не длиннее max_len символов, стараясь резать по предложениям.

    Алгоритм:
    1. Если текст и так короче max_len — возвращаем один элемент.
    2. Режем по "границам предложений" (., ?, !, …, перенос строки).
    3. Собираем предложения в чанки, пока не превысим max_len.
    4. Если одно "предложение" само по себе длиннее max_len, режем его тупо по символам.
    """
    text = (text or "").strip()
    if not text:
        return []

    if len(text) <= max_len:
        return [text]

    # Разбиваем по границам предложений / переносам строк
    # Примерно: "....? " или "...\n"
    sentences = re.split(r"(?<=[\.\?\!\…])\s+|\n+", text)

    chunks: List[str] = []
    current = ""

    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue

        # Если одно "предложение" превышает max_len — режем его по символам
        if len(sent) > max_len:
            # Сначала закрываем накопленный текущий чанк
            if current:
                chunks.append(current.strip())
                current = ""

            for i in range(0, len(sent), max_len):
                part = sent[i : i + max_len].strip()
                if part:
                    chunks.append(part)
            continue

        # Пытаемся добавить предложение в текущий чанк
        if not current:
            current = sent
        elif len(current) + 1 + len(sent) <= max_len:
            current += " " + sent
        else:
            # Текущий чанк заполнен — сохраняем и начинаем новый
            chunks.append(current.strip())
            current = sent

    if current:
        chunks.append(current.strip())

    return chunks


async def _request_speechkit_stream(
    *,
    text: str,
    voice: str,
    api_key: str,
    endpoint: str,
    role: str | None = None,
    speed: float | None = None,
    unsafe_mode: bool | None = None,
    timeout: float = 60.0,
) -> bytes:
    """
    Делает запрос в Yandex SpeechKit TTS v3 (REST, UtteranceSynthesis) и
    возвращает байты OGG_OPUS из потока ответов.

    - URL: POST https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis
    - Аутентификация: Authorization: Api-Key <API_KEY>
    - Формат аудио: OGG_OPUS (контейнер OGG с кодеком Opus)
    """

    if not api_key:
        raise TTSError("SPEECHKIT_API_KEY не задан в окружении")

    url = endpoint.rstrip("/") if endpoint else "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis"

    headers = {
        "Authorization": f"Api-Key {api_key}",
        "Content-Type": "application/json",
    }

    # Hints: по спецификации каждый hint должен содержать только одно поле
    hints: List[Dict[str, Any]] = [{"voice": voice}]
    if role:
        hints.append({"role": role})
    if speed is not None:
        # В REST API v3 speed — строка, но число тоже корректно сериализуется,
        # однако приведём к строке для явной совместимости.
        hints.append({"speed": str(speed)})

    payload: Dict[str, Any] = {
        "text": text,
        "hints": hints,
        "outputAudioSpec": {
            "containerAudio": {
                # OGG_OPUS — контейнер OGG и кодек OPUS, идеально для Telegram voice
                "containerAudioType": "OGG_OPUS",
            }
        },
    }

    if unsafe_mode is not None:
        payload["unsafeMode"] = bool(unsafe_mode)

    async with httpx.AsyncClient(timeout=timeout) as client:
        # UtteranceSynthesis возвращает стрим JSON-объектов с чанками аудио (base64 в audioChunk.data)
        async with client.stream("POST", url, headers=headers, json=payload) as resp:
            if resp.status_code >= 400:
                # Читаем тело для детального сообщения об ошибке
                body = await resp.aread()
                # Пытаемся распарсить JSON, если это он
                try:
                    detail = json.loads(body.decode("utf-8", "ignore"))
                except Exception:
                    detail = body.decode("utf-8", "ignore")
                raise TTSError(f"SpeechKit HTTP {resp.status_code}: {detail}")

            audio_chunks: List[bytes] = []

            async for line in resp.aiter_lines():
                if not line:
                    continue

                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    # На всякий случай игнорируем «мусорные» строки
                    continue

                # Бывают варианты, когда полезная нагрузка лежит в obj["result"]
                payload_obj = obj.get("result", obj)

                audio_chunk = payload_obj.get("audioChunk") or {}
                b64_data = audio_chunk.get("data")
                if not b64_data:
                    continue

                try:
                    audio_chunks.append(base64.b64decode(b64_data))
                except Exception as e:  # noqa: BLE001
                    raise TTSError(f"Ошибка декодирования audioChunk из base64: {e}") from e

            if not audio_chunks:
                raise TTSError("SpeechKit не вернул аудиоданные (audioChunk.data отсутствует)")

            return b"".join(audio_chunks)


async def synthesize_speech(text: str, language: str) -> bytes:
    """
    Генерирует речь для `text` на `language` и возвращает байты OGG (OGG_OPUS).

    Сигнатура полностью совместима с существующим кодом:
    - async def synthesize_speech(text: str, language: str) -> bytes

    Дополнительно:
    - Если текст длиннее лимита, он автоматически режется на несколько запросов.
    """
    voice = _voice_for_language(language)

    api_key = getattr(settings, "SPEECHKIT_API_KEY", None)
    endpoint = getattr(
        settings,
        "SPEECHKIT_TTS_ENDPOINT",
        "https://tts.api.cloud.yandex.net/tts/v3/utteranceSynthesis",
    )

    role = getattr(settings, "SPEECHKIT_VOICE_ROLE", None)
    speed = getattr(settings, "SPEECHKIT_SPEED", None)
    unsafe_mode = getattr(settings, "SPEECHKIT_UNSAFE_MODE", None)

    if language != 'ru':
        role = None

    # Лимит на размер текста в одном запросе (документация говорит о ~5000 символов).
    # Берём чуть меньше, чтобы с запасом вписаться.
    max_chars_per_request = 4800

    chunks = _split_text_into_chunks(text, max_len=max_chars_per_request)
    if not chunks:
        raise TTSError("Пустой текст для синтеза речи")

    all_audio: List[bytes] = []

    for idx, part in enumerate(chunks):
        # Можно при желании логировать чанки по idx
        audio_bytes = await _request_speechkit_stream(
            text=part,
            voice=voice,
            api_key=api_key,
            endpoint=endpoint,
            role=role,
            speed=float(speed) if speed is not None else None,
            unsafe_mode=unsafe_mode,
            timeout=90.0,
        )
        all_audio.append(audio_bytes)

    # Для OGG Opus допустимо конкатенировать несколько потоков подряд
    return b"".join(all_audio)
