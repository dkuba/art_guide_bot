# app/services/dedupe.py
from redis.asyncio import from_url

from app.core.config import settings

_redis = from_url(settings.REDIS_DEDUP_URL, encoding="utf-8", decode_responses=True)

async def mark_seen(key: str, ttl: int = 1800) -> bool:
    # True, если ключ создан впервые (NX), иначе False
    return await _redis.set(key, "1", ex=ttl, nx=True) is True

# per-user generation lock -------------------------------------------
_USER_LOCK_KEY = "user:{uid}:gen_lock"

async def acquire_user_gen_lock(user_id: int, ttl: int = 300) -> bool:
    """
    Возвращает True, если лок получен (первый запрос), иначе False.
    TTL — защитный, чтобы лок сам снялся даже при крэше воркера.
    """
    key = _USER_LOCK_KEY.format(uid=user_id)
    return await _redis.set(key, "1", ex=ttl, nx=True) is True

async def release_user_gen_lock(user_id: int) -> None:
    """Снимает пользовательский лок (идемпотентно)."""
    key = _USER_LOCK_KEY.format(uid=user_id)
    try:
        await _redis.delete(key)
    except Exception:
        # не мешаем основному потоку
        pass