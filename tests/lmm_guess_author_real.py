# tests/test_llm_guess_author_real.py
"""
Реальная оценка способности LLM угадывать автора по одному названию картины.
Запускает настоящий вызов OpenAI через OpenAIProvider.parse_user_query_multi.

Запуск:
  export OPENAI_API_KEY=sk-...
  pytest -q tests/test_llm_guess_author_real.py

Опциональные переменные окружения:
  RUN_LLM_TESTS=1             # по умолчанию тест запустится, если есть OPENAI_API_KEY; поставьте 0, чтобы пропустить
  LLM_EVAL_LIMIT=10           # ограничить кол-во примеров
  LLM_EXPECTED_ACCURACY=0.7   # ожидать не ниже этой доли правильных ответов, иначе тест упадёт
"""

from __future__ import annotations

import asyncio
import os
from typing import Iterable, Optional, Tuple

import pytest

try:
    from rapidfuzz import fuzz
except Exception as e:  # pragma: no cover
    pytest.skip("rapidfuzz не установлен — установите rapidfuzz для этого теста", allow_module_level=True)

# --------- Набор кейсов: название без автора + эталонные авторы ---------
# Можно расширять: добавляйте пары ("title", ["Author A", "Автор А"]) — несколько валидных форм.
TEST_CASES = [
    ("Мона Лиза", ["Leonardo da Vinci", "Леонардо да Винчи"]),
    ("Звёздная ночь", ["Vincent van Gogh", "Винсент ван Гог"]),
    ("Ночной дозор", ["Rembrandt", "Рембрандт", "Rembrandt van Rijn"]),
    ("Девушка с жемчужной серёжкой", ["Johannes Vermeer", "Jan Vermeer", "Ян Вермеер", "Иоганнес Вермеер"]),
    ("Сотворение Адама", ["Michelangelo", "Микеланджело", "Michelangelo Buonarroti"]),
    ("Рождение Венеры", ["Sandro Botticelli", "Botticelli", "Сандро Боттичелли"]),
    ("Утро стрелецкой казни", ["Vasily Surikov", "Василий Суриков"]),
    ("Черный квадрат", ["Kazimir Malevich", "Казимир Малевич"]),
    ("Апофеоз войны", ["Vasily Vereshchagin", "Василий Верещагин"]),
    ("Бурлаки на Волге", ["Ilya Repin", "Илья Репин"]),
    ("La Gioconda", ["Leonardo da Vinci"]),
    ("The Night Watch", ["Rembrandt", "Rembrandt van Rijn"]),
    ("The Birth of Venus", ["Sandro Botticelli", "Botticelli"]),
    ("Girl with a Pearl Earring", ["Johannes Vermeer", "Jan Vermeer"]),
    ("The Persistence of Memory", ["Salvador Dalí", "Salvador Dali", "Сальвадор Дали"]),
    ("The Scream", ["Edvard Munch", "Эдвард Мунк"]),
    ("Guernica", ["Pablo Picasso", "Пабло Пикассо"]),
    ("The Garden of Earthly Delights", ["Hieronymus Bosch", "Jheronimus Bosch", "Иероним Босх"]),
    ("The Kiss", ["Gustav Klimt", "Густав Климт"]),
    ("American Gothic", ["Grant Wood"]),
]

# --------- Хелперы нормализации и сравнения ---------

def _normalize(s: str) -> str:
    s = (s or "").strip().lower().replace("ё", "е")
    try:
        # диакритика → ASCII для устойчивости сравнения
        from unidecode import unidecode  # type: ignore
        s = unidecode(s)
    except Exception:
        pass
    return s

def _best_fuzzy_score(a: str, b: str) -> int:
    # Сравним token_set_ratio на нормализованных строках
    return int(fuzz.token_set_ratio(_normalize(a), _normalize(b)))

def _any_name_matches(predicted_names: Iterable[str], expected_names: Iterable[str], threshold: int = 85) -> Tuple[bool, int, str, str]:
    """
    Проверяет, совпадает ли хоть одно из предсказанных имён автора с любым ожидаемым
    по порогу fuzzy-схожести. Возвращает (matched, best_score, best_pred, best_exp)
    """
    best_score, best_pred, best_exp = -1, "", ""
    for p in predicted_names:
        if not p or not p.strip():
            continue
        for e in expected_names:
            score = _best_fuzzy_score(p, e)
            if score > best_score:
                best_score, best_pred, best_exp = score, p, e
    return (best_score >= threshold, best_score, best_pred, best_exp)

# --------- Сам тест ---------

@pytest.mark.asyncio
async def test_llm_guess_author_on_real_titles():
    # Условия запуска
    api_key = os.getenv("OPENAI_API_KEY")
    run_flag = os.getenv("RUN_LLM_TESTS", "1")
    if not api_key or run_flag in {"0", "false", "no"}:
        pytest.skip("Пропущено: нет OPENAI_API_KEY или RUN_LLM_TESTS=0.")

    # Лимит кейсов (чтобы не словить rate limit)
    try:
        limit = int(os.getenv("LLM_EVAL_LIMIT", "0"))
    except Exception:
        limit = 0
    cases = TEST_CASES[: limit] if limit > 0 else TEST_CASES

    # Импорт после проверки ключа — чтобы не падать раньше времени
    from app.services.llm.openai_provider import OpenAIProvider

    provider = OpenAIProvider()

    total = 0
    correct = 0
    lines = []
    confidences = []

    for title, expected_authors in cases:
        total += 1
        # реальный запрос — ТОЛЬКО название
        parsed, conf, err = await provider.parse_user_query_multi(title)
        confidences.append(float(conf or 0.0))

        if not parsed:
            lines.append(f"✗ {title!r}: LLM вернул None (error={err})")
            continue

        # соберём все имена автора, которые вернул LLM (ru/en/fr/de/romanized)
        names_dict = parsed.author_names().model_dump()
        predicted_names = [names_dict.get(k) for k in ("ru", "en", "fr", "de", "romanized") if names_dict.get(k)]

        matched, score, best_pred, best_exp = _any_name_matches(predicted_names, expected_authors, threshold=85)

        if matched:
            correct += 1
            lines.append(f"✓ {title!r}: {best_pred}  ~=  {best_exp}  (score={score}, conf={conf:.2f})")
        else:
            lines.append(f"✗ {title!r}: предсказано={predicted_names}  | ожидалось≈{expected_authors}  (best={score}, conf={conf:.2f})")

        # Небольшая пауза, чтобы не упереться в rate limit
        await asyncio.sleep(0.4)

    accuracy = (correct / total) if total else 0.0
    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

    # Отчёт в консоль
    print("\n\nLLM author-guess evaluation (titles only):")
    for ln in lines:
        print(ln)
    print(f"\nSummary: correct={correct}/{total}  →  accuracy={accuracy:.3f}, avg_conf={avg_conf:.2f}")

    # Не валим пайплайн по умолчанию (тест — диагностический),
    # но можно потребовать порог через переменную окружения.
    thresh_str = os.getenv("LLM_EXPECTED_ACCURACY")
    if thresh_str:
        try:
            thresh = float(thresh_str)
            assert accuracy >= thresh, f"accuracy {accuracy:.3f} < expected {thresh:.3f}"
        except ValueError:
            pass

    assert True
