# app/services/parse_painting.py
"""
Поиск картины и автора по произвольному вводу пользователя (мультиязычно) с LLM-фолбэком.

Ключевые моменты:
- Автор определяется первым (author-first) по max(token_set_ratio, partial_ratio) с ASCII-нормализацией.
- Из запроса вырезаются токены автора по близости на уровне токенов (порог 0.80).
- Название сравнивается soft TF-IDF (IDF-взвешенное 1:1 сопоставление) с допуском опечаток (порог 0.75).
- Сводный балл = min(title_score, author_score).
- Решение:
  1) HARD_ACCEPT: min(title, author) ≥ 0.85
  2) RELAXED_ACCEPT: author ≥ 0.92, title ≥ 0.80 и уникальность по title среди работ автора (margin ≥ 0.06)
- Title-only режим (если автора уверенно не нашли): динамические пороги по длине запроса.
  * len=2 → title_f1 ≥ 0.94, margin ≥ 0.18, покрытие запроса ≥ 1.0 (оба токена должны найтись)
  * len=3 → title_f1 ≥ 0.90, margin ≥ 0.12, покрытие ≥ 2/3
  * len≥4 → title_f1 ≥ 0.88, margin ≥ 0.10 (покрытие нестрогое)
  * len=1 → не принимаем (слишком общий запрос)
- Гарантируем согласованность painting_id ↔ author_id.
- При низкой уверенности LLM прокидываем пользователю пояснение из "notes" через специальный сентинел.
"""
from __future__ import annotations

import math
import re
from typing import Dict, Iterable, Optional, Set, Tuple

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.author_translation import AuthorTranslation
from app.models.painting import Painting
from app.models.painting_translation import PaintingTranslation
from app.services.llm.factory import get_llm_provider

LLM_NOTES_SENTINEL = "__LLM_NOTES__:"  # parsed_title, начинающийся с этого префикса -> показать заметку

# ── Пороговые значения ────────────────────────────────────────────────────────
A_HARD = 0.85
T_HARD = 0.85
A_STRONG = 0.92
T_SOFT = 0.80
MARGIN = 0.06  # уникальность лучшего кандидата по title среди работ автора

# Доп. пороги для опечаток
AUTHOR_MIN_ACCEPT = 0.65          # было 0.70 — опустили, чтобы ловить 'Vinchi'
TITLE_TOKEN_SIM_THRESHOLD = 0.75  # было 0.84 — допускаем 'Liza' ~ 'Lisa'

# ── Нормализация / токенизация ────────────────────────────────────────────────
def _normalize_text(s: str) -> str:
    s = (s or "").strip().lower()
    s = s.replace("ё", "е")
    s = re.sub(r"[“”«»„`´’']", '"', s)
    s = re.sub(r"[–—−‐-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


try:
    from unidecode import unidecode  # type: ignore
except Exception:  # pragma: no cover
    unidecode = None


def _to_ascii_like(s: str) -> str:
    if unidecode is not None:
        return _normalize_text(unidecode(s))
    return _normalize_text(s)


def _tokens(s: str) -> list[str]:
    # оставляем латиницу/кириллицу/цифры и пробелы
    s = re.sub(r"[^\w\s\u0400-\u04FF]", " ", _normalize_text(s))
    return [t for t in re.split(r"\s+", s) if t]


# ── Близость токенов (нормализованный Левенштейн) ────────────────────────────
def _lev_sim(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    la, lb = len(a), len(b)
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur0 = prev[0] + 1
        cur = [cur0]
        ai = a[i - 1]
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur.append(min(
                prev[j] + 1,      # удаление
                cur[j - 1] + 1,   # вставка
                prev[j - 1] + cost,  # замена
            ))
        prev = cur
    dist = prev[-1]
    return 1.0 - (dist / max(la, lb))


# ── IDF и soft TF-IDF ────────────────────────────────────────────────────────
def _build_idf(painting_rows: Iterable[PaintingTranslation]) -> dict[str, float]:
    docs = [_tokens(row.title or "") for row in painting_rows]
    N = len(docs) or 1
    df: dict[str, int] = {}
    for d in docs:
        for tok in set(d):
            df[tok] = df.get(tok, 0) + 1
    idf: dict[str, float] = {}
    for tok, c in df.items():
        idf[tok] = math.log((N + 1) / (c + 1)) + 1.0  # add-one сглаживание
    return idf


def _soft_tfidf_f1(query: str, title: str, idf: dict[str, float], sim_threshold: float = TITLE_TOKEN_SIM_THRESHOLD) -> float:
    f1, _, _ = _soft_tfidf_f1_details(query, title, idf, sim_threshold=sim_threshold)
    return f1


def _soft_tfidf_f1_details(
    query: str,
    title: str,
    idf: dict[str, float],
    *,
    sim_threshold: float = TITLE_TOKEN_SIM_THRESHOLD,
) -> tuple[float, int, int]:
    """
    Вернёт (f1, matched_q_tokens, total_q_tokens).
    matched_q_tokens — сколько токенов запроса нашло 1:1 пару в названии с похожестью ≥ sim_threshold.
    """
    q = _tokens(query)
    t = _tokens(title)
    total_q = len(q)
    if not q or not t:
        return 0.0, 0, total_q

    used_t: set[int] = set()
    w_match = 0.0
    w_q = sum(idf.get(tok, 1.0) for tok in q)
    w_t = sum(idf.get(tok, 1.0) for tok in t)

    matched_q = 0
    for qi in q:
        best_j = -1
        best_s = 0.0
        for j, tj in enumerate(t):
            if j in used_t:
                continue
            s = _lev_sim(qi, tj)
            if s > best_s:
                best_s, best_j = s, j
        if best_j >= 0 and best_s >= sim_threshold:
            w_match += min(idf.get(qi, 1.0), idf.get(t[best_j], 1.0))
            used_t.add(best_j)
            matched_q += 1

    precision = (w_match / w_q) if w_q else 0.0
    recall    = (w_match / w_t) if w_t else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return f1, matched_q, total_q


# ── Вспомогательные функции для авторов/титулов ──────────────────────────────
def _best_author_match(candidate: str, authors: Iterable[AuthorTranslation]) -> tuple[Optional[AuthorTranslation], float]:
    """
    Возвращает лучшего автора и его уверенность [0..1].
    Используем max из:
      - token_set_ratio(normalized),
      - token_set_ratio(ascii-normalized),
      - partial_ratio(ascii-normalized),
      - max токенной похожести (норм. Левенштейн) между ЛЮБЫМИ токенами запроса и имени.
    Это позволяет уверенно распознавать одиночные фамилии в составе запроса
    (напр., '... брюллов').
    """
    cand_norm = _normalize_text(candidate)
    cand_ascii = _to_ascii_like(candidate)

    cand_tokens_ascii = _tokens(cand_ascii)
    best_item: Optional[AuthorTranslation] = None
    best_score = -1

    for it in authors:
        name = it.name or ""
        name_norm = _normalize_text(name)
        name_ascii = _to_ascii_like(name)
        name_tokens_ascii = _tokens(name_ascii)

        # 1) классические метрики по всей строке
        s1 = fuzz.token_set_ratio(cand_norm, name_norm)
        s2 = fuzz.token_set_ratio(cand_ascii, name_ascii)
        s3 = fuzz.partial_ratio(cand_ascii, name_ascii)

        # 2) токенная метрика: лучший матч между ЛЮБЫМИ токенами (устойчиво к "брюллов")
        s4 = 0
        if cand_tokens_ascii and name_tokens_ascii:
            # максимальная попарная похожесть в [0..100]
            s4 = int(round(100 * max(
                _lev_sim(qt, nt) for qt in cand_tokens_ascii for nt in name_tokens_ascii
            )))

        score = max(s1, s2, s3, s4)
        if score > best_score:
            best_item, best_score = it, score

    return best_item, max(0.0, min(1.0, best_score / 100.0))


def _author_aliases(author_id: int, author_rows: Iterable[AuthorTranslation]) -> list[str]:
    return [(row.name or "") for row in author_rows if row.author_id == author_id]


def _strip_author_aliases(text: str, aliases: Iterable[str]) -> str:
    """
    Вырезаем из запроса токены, похожие на токены из любых алиасов автора.
    Это снимает "шум" даже при опечатках (например, 'vinchi' ~ 'vinci').
    """
    q_tok = _tokens(text)
    alias_tok: list[str] = []
    for a in aliases:
        alias_tok.extend(_tokens(a))

    keep: list[str] = []
    for qt in q_tok:
        sim_max = max((_lev_sim(qt, at) for at in alias_tok), default=0.0)
        if sim_max < 0.80:  # токен не похож на авторский — оставляем
            keep.append(qt)
    return " ".join(keep)


def _author_name_by_id(author_id: int, author_rows: Iterable[AuthorTranslation]) -> Optional[str]:
    for r in author_rows:
        if r.author_id == author_id and (r.name or "").strip():
            return (r.name or "").strip()
    return None


# ── Редкие токены и их покрытие (без "генериков") ────────────────────────────
def _rare_query_terms(query: str, idf_map: dict[str, float], k: int = 3, thresh: float = 3.5) -> list[str]:
    """
    Возвращает до k самых «редких» токенов по IDF, чьё значение ≥ thresh.
    """
    toks = _tokens(query)
    scored = [(t, idf_map.get(t, 0.0)) for t in toks]
    rare = [t for t, w in sorted(scored, key=lambda x: x[1], reverse=True) if w >= thresh]
    return rare[:k]


def _rare_match_coverage(rare_terms: list[str], title_tokens: set[str], *, sim: float = 0.84) -> float:
    """
    Доля редких токенов из запроса, нашедших матч в названии кандидата.
    Матчим по норм. Левенштейну ≥ sim (чтобы ловить 'dreyfus' ~ 'дрейфуса').
    """
    if not rare_terms:
        return 1.0
    matched = 0
    for rt in rare_terms:
        # точное совпадение быстро
        if rt in title_tokens:
            matched += 1
            continue
        # иначе ищем близкий токен
        if any(_lev_sim(rt, tt) >= sim for tt in title_tokens):
            matched += 1
    return matched / max(1, len(rare_terms))


def _string_sim(a: str, b: str) -> float:
    """Нормализованная похожесть двух строк целиком (0..1)."""
    return _lev_sim(_normalize_text(a), _normalize_text(b))


# ── LLM fallback ─────────────────────────────────────────────────────────────
async def _llm_linking_or_text(
    *,
    db: AsyncSession,
    text: str,
    min_conf: float,
    author_rows: list[AuthorTranslation],
    painting_rows: list[PaintingTranslation],
    pid_to_aid: Dict[int, Optional[int]],
) -> tuple[int | None, int | None, str | None, str | None]:
    """
    Парсинг через LLM + попытка линковки к БД.
    ВАЖНО: если линковка не удалась, но confidence достаточен — возвращаем сырые тексты (title/author),
    чтобы хендлер мог создать новую картину.
    """
    provider = get_llm_provider()
    parsed, final_conf, err = await provider.parse_user_query_multi(text)
    if err:
        return None, None, None, None

    pdata = _to_plain_dict(parsed)

    # Низкая уверенность → вернуть заметку (если есть), иначе пусто
    note = (pdata.get("notes") or "") if isinstance(pdata, dict) else ""
    if (final_conf or 0.0) < float(min_conf):
        if note:
            return None, None, f"{LLM_NOTES_SENTINEL}{note}", None
        return None, None, None, None

    # --- безопасное извлечение автора/названия из pdata ---
    author_blob = _to_plain_dict(pdata.get("author"))
    names = _to_plain_dict(author_blob.get("names"))
    aliases = author_blob.get("aliases") or []
    cand_author = (
        names.get("ru") or names.get("en") or names.get("fr") or names.get("de")
        or (aliases[0] if aliases else None)
    )

    painting_blob = _to_plain_dict(pdata.get("painting"))
    title_names = _to_plain_dict(painting_blob.get("titles"))
    cand_title = title_names.get("ru") or title_names.get("en") or title_names.get("fr") or title_names.get("de")

    # --- Попытка линковки к БД (если получится — отлично, вернём ID) ---
    a_row, _a_conf = _best_author_match(cand_author or text, author_rows)
    if a_row:
        idf = _build_idf(painting_rows)

        # Усиленная стратегия выбора картины у найденного автора:
        # - Требуем минимальный балл (SCORE_MIN) и зазор от 2-го места (MARGIN_MIN)
        # - Редкие токены из запроса должны покрываться в названии (доля ≥ RARE_COVERAGE_MIN)
        ref = _normalize_text(cand_title or text)
        query_tokens = set(_tokens(ref))
        rare_terms = _rare_query_terms(ref, idf)

        SCORE_MIN = 0.80
        MARGIN_MIN = 0.10

        # Базовые требования к покрытию редкостей:
        #  - если редкий токен один → должен покрыться полностью (1.0)
        #  - если 2+ → достаточно 0.5 (хотя бы половина)
        if len(rare_terms) <= 1:
            RARE_COVERAGE_MIN = 1.0
        else:
            RARE_COVERAGE_MIN = 0.5

        # Если есть редкий длинный токен (≥5), ужесточаем требования
        if any(len(t) >= 5 for t in rare_terms):
            SCORE_MIN += 0.03
            MARGIN_MIN += 0.03
            # Для длинных редкостей просим ≥ 2/3 покрытия, если их 3 и более
            if len(rare_terms) >= 3:
                RARE_COVERAGE_MIN = max(RARE_COVERAGE_MIN, 2/3)

        best_pid: Optional[int] = None
        best_title_text: Optional[str] = None
        best_score = 0.0
        second_score = 0.0

        for prow in painting_rows:
            if pid_to_aid.get(prow.painting_id) != a_row.author_id:
                continue

            title = (prow.title or "")
            tnorm = _normalize_text(title)
            title_tokens = set(_tokens(tnorm))

            # Покрытие редких токенов — обязательное условие, если редкости есть
            rare_cov = _rare_match_coverage(rare_terms, title_tokens)
            if rare_terms and rare_cov < RARE_COVERAGE_MIN:
                continue

            f1 = _soft_tfidf_f1(ref, tnorm, idf)   # [0..1]
            ssim = _string_sim(ref, tnorm)         # [0..1]
            score = 0.70 * f1 + 0.30 * ssim

            if score > best_score:
                second_score = best_score
                best_score = score
                best_pid = prow.painting_id
                best_title_text = (prow.title or "").strip() or None
            elif score > second_score:
                second_score = score

        # Согласованность + качественные пороги
        if best_pid is not None and pid_to_aid.get(best_pid) == a_row.author_id:
            margin = best_score - second_score
            if best_score >= SCORE_MIN and margin >= MARGIN_MIN:
                return (
                    best_pid,
                    a_row.author_id,
                    best_title_text,
                    (a_row.name or "").strip() or None,
                )

    # --- Линковка не удалась, но LLM уверен → вернём сырые тексты ---
    return (
        None,
        None,
        (cand_title or "").strip() or None,
        (cand_author or "").strip() or None,
    )


def _to_plain_dict(obj) -> dict:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    # Pydantic v2
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump(exclude_none=True)
        except Exception:
            pass
    # Pydantic v1
    if hasattr(obj, "dict"):
        try:
            return obj.dict(exclude_none=True)
        except Exception:
            pass
    # На всякий случай — ничего умнее не знаем
    return {}


# ── Публичный API ────────────────────────────────────────────────────────────
async def find_painting_and_author_any_lang(
    db: AsyncSession,
    text: str,
    *,
    use_llm: bool = False,          # [PATCH] раньше было False — теперь по умолчанию включён LLM
    min_conf: float = 0.65,
) -> tuple[int | None, int | None, str | None, str | None]:
    """
    Возвращает: (painting_id | None, author_id | None, parsed_title | None, parsed_author | None)

    Гарантия согласованности: если возвращены и painting_id, и author_id — то
    эта картина принадлежит именно этому автору. Иначе — LLM/подсказка.
    """
    raw = (text or "").strip()
    if not raw:
        return None, None, None, None

    # 1) Сбор всех переводов из БД (все языки)
    author_rows = list((await db.execute(select(AuthorTranslation))).scalars().all())
    painting_rows = list((await db.execute(select(PaintingTranslation))).scalars().all())

    # Карта согласованности painting_id -> author_id
    all_painting_ids: Set[int] = {r.painting_id for r in painting_rows}
    pid_to_aid: Dict[int, Optional[int]] = {
        pid: aid
        for pid, aid in (
            await db.execute(select(Painting.id, Painting.author_id).where(Painting.id.in_(all_painting_ids)))
        ).all()
    }

    llm_attempted = False  # [PATCH] страхуем финальный фолбэк

    # 2) Автор-сначала (устойчиво к опечаткам и лишним словам)
    best_author_row, author_conf = _best_author_match(raw, author_rows)

    # ── 2a) Если автора уверенно НЕ нашли — Title-only путь до LLM ───────────
    if not best_author_row or author_conf < AUTHOR_MIN_ACCEPT:
        idf = _build_idf(painting_rows)
        q_tokens = _tokens(raw)
        q_len = len(q_tokens)

        # для len=1 — слишком общий запрос, сразу обходим title-only
        if q_len >= 2:
            best_pid: Optional[int] = None
            best_title_text: Optional[str] = None
            best_t = 0.0
            best_cov = 0.0
            second_t = 0.0

            for prow in painting_rows:
                f1, matched_q, total_q = _soft_tfidf_f1_details(raw, (prow.title or ""), idf)
                cov = (matched_q / total_q) if total_q else 0.0
                if f1 > best_t:
                    second_t = best_t
                    best_t = f1
                    best_cov = cov
                    best_pid = prow.painting_id
                    best_title_text = (prow.title or "").strip() or None
                elif f1 > second_t:
                    second_t = f1

            # Динамические пороги
            if q_len == 2:
                t_req, margin_req, cov_req = 0.94, 0.18, 1.0
            elif q_len == 3:
                t_req, margin_req, cov_req = 0.90, 0.12, (2/3)
            else:  # q_len >= 4
                t_req, margin_req, cov_req = 0.88, 0.10, 0.0

            if best_pid is not None and best_t >= t_req and (best_t - second_t) >= margin_req and best_cov >= cov_req:
                best_author_id = pid_to_aid.get(best_pid)
                if best_author_id:
                    return (
                        best_pid,
                        best_author_id,
                        best_title_text,
                        _author_name_by_id(best_author_id, author_rows),
                    )

        # Иначе — LLM (если разрешено)
        if use_llm:
            pid, aid, t, a = await _llm_linking_or_text(
                db=db,
                text=raw,
                min_conf=min_conf,
                author_rows=author_rows,
                painting_rows=painting_rows,
                pid_to_aid=pid_to_aid,
            )
            llm_attempted = True  # [PATCH]
            if isinstance(t, str) and t.startswith(LLM_NOTES_SENTINEL):
                return None, None, t, None
            if pid and aid and pid_to_aid.get(pid) != aid:
                pid = None
            if pid is not None or aid is not None or t or a:
                return pid, aid, t, a
        # если LLM выключен — продолжаем к финальной страховке ниже
    else:
        # 3) Тайтл среди работ выбранного автора (soft TF-IDF)
        aliases = _author_aliases(best_author_row.author_id, author_rows)
        q_wo_author = _strip_author_aliases(raw, aliases)

        # IDF считаем по всему корпусу названий (устойчивее)
        idf = _build_idf(painting_rows)

        best_pid: Optional[int] = None
        best_title_text: Optional[str] = None
        best_t = 0.0
        second_t = 0.0

        for prow in painting_rows:
            if pid_to_aid.get(prow.painting_id) != best_author_row.author_id:
                continue
            f1 = _soft_tfidf_f1(q_wo_author, (prow.title or ""), idf)
            if f1 > best_t:
                second_t = best_t
                best_t = f1
                best_pid = prow.painting_id
                best_title_text = (prow.title or "").strip() or None
            elif f1 > second_t:
                second_t = f1

        # 4) Решение по порогам
        overall = min(best_t, author_conf)

        hard_ok = (overall >= min(A_HARD, T_HARD))
        relaxed_ok = (author_conf >= A_STRONG and best_t >= T_SOFT and (best_t - second_t) >= MARGIN)

        if (best_pid is not None) and (hard_ok or relaxed_ok):
            # Согласованность по карте (на случай неожиданных несоответствий)
            if pid_to_aid.get(best_pid) != best_author_row.author_id:
                best_pid = None

        if best_pid is not None and (hard_ok or relaxed_ok):
            return (
                best_pid,
                best_author_row.author_id,
                best_title_text,
                (best_author_row.name or "").strip() or None,
            )

        # 5) LLM-фолбэк (если включен)
        if use_llm:
            pid, aid, t, a = await _llm_linking_or_text(
                db=db,
                text=raw,
                min_conf=min_conf,
                author_rows=author_rows,
                painting_rows=painting_rows,
                pid_to_aid=pid_to_aid,
            )
            llm_attempted = True  # [PATCH]
            if isinstance(t, str) and t.startswith(LLM_NOTES_SENTINEL):
                return None, None, t, None
            if pid and aid and pid_to_aid.get(pid) != aid:
                pid = None
            if pid is not None or aid is not None or t or a:
                return pid, aid, t, a

    # 6) Ничего уверенного → финальная страховка: если LLM ещё не вызывали, вызовем сейчас
    if use_llm and not llm_attempted:  # [PATCH]
        pid, aid, t, a = await _llm_linking_or_text(
            db=db,
            text=raw,
            min_conf=min_conf,
            author_rows=author_rows,
            painting_rows=painting_rows,
            pid_to_aid=pid_to_aid,
        )
        if isinstance(t, str) and t.startswith(LLM_NOTES_SENTINEL):
            return None, None, t, None
        if pid and aid and pid_to_aid.get(pid) != aid:
            pid = None
        if pid is not None or aid is not None or t or a:
            return pid, aid, t, a

    return None, None, None, None
