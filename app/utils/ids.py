#app/utils/ids.py
"""
Генератор стабильных коротких task_id для Celery.
Не для криптографии — только для дедупликации задач.
"""

from __future__ import annotations

import hashlib


def tid(prefix: str, *parts: str) -> str:
    """
    Стабильный короткий task_id вида "<prefix>:<sha1-16hex>".

    - prefix: короткий идентификатор типа задачи (напр. "gdaa", "gcnp")
    - parts: любые текстовые части, из которых формируется уникальность
    """
    raw = "|".join((p or "").strip().lower() for p in parts if p is not None)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}:{digest}"
