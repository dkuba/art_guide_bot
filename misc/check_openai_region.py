#misc\check_openai_region.py
# -*- coding: utf-8 -*-
"""
Проверка доступности OpenAI API из текущего региона.
Расширенная версия: перед запросом выводит внешний IP, страну/город (по GeoIP),
а также диагностирует конкретно ошибку `unsupported_country_region_territory`.

Использование:
    pip install --upgrade openai httpx
    export OPENAI_API_KEY=sk-...
    python check_openai_region.py --model gpt-4o-mini

Опции:
    --model      Модель для минимального запроса (по умолчанию: gpt-4o-mini)
    --timeout    Таймаут сетевых запросов в секундах (по умолчанию: 15)
    --verbose    Печатать расширенную диагностику (JSON ошибки и пр.)
"""

import argparse
import asyncio
import json
import os
import sys
from typing import Any, Dict, Optional

import httpx
from dotenv import load_dotenv
from openai import (APIStatusError, AsyncOpenAI, AuthenticationError,
                    PermissionDeniedError)

load_dotenv()

GEO_IP_SERVICES = {
    "ip": "https://api64.ipify.org?format=json",
    # Используем ipwho.is: без ключа, стабильно, даёт страну/город/ASN
    "geo": "https://ipwho.is/{ip}?fields=ip,success,type,continent,region,city,country,country_code,latitude,longitude,connection",
}


def _env_proxies() -> Dict[str, Optional[str]]:
    return {
        "HTTP_PROXY": os.getenv("HTTP_PROXY") or os.getenv("http_proxy"),
        "HTTPS_PROXY": os.getenv("HTTPS_PROXY") or os.getenv("https_proxy"),
        "ALL_PROXY": os.getenv("ALL_PROXY") or os.getenv("all_proxy"),
    }


async def resolve_ip_and_geo(timeout: int = 15) -> Dict[str, Any]:
    out: Dict[str, Any] = {"ip": None, "geo": None}
    async with httpx.AsyncClient(timeout=timeout) as client:
        # 1) Внешний IP
        r_ip = await client.get(GEO_IP_SERVICES["ip"])
        r_ip.raise_for_status()
        ip_data = r_ip.json()
        ip = ip_data.get("ip")
        out["ip"] = ip

        # 2) GeoIP
        if ip:
            r_geo = await client.get(GEO_IP_SERVICES["geo"].format(ip=ip))
            r_geo.raise_for_status()
            geo = r_geo.json()
            out["geo"] = geo
    return out


async def check_openai_region(model: str, timeout: int = 15, verbose: bool = False) -> int:
    """
    Возвращает код выхода:
      0 — доступ есть
      2 — региональный бан (unsupported_country_region_territory)
      1 — иная ошибка
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("❌ OPENAI_API_KEY не установлен в переменных окружения.")
        return 1

    client = AsyncOpenAI(api_key=api_key, timeout=timeout)

    try:
        # Минимальный запрос — сгенерировать 1 токен
        resp = await client.responses.create(
            model=model,
            input="Say 'ok'",
            max_output_tokens=1,
        )
        text = getattr(resp, "output_text", None) or getattr(resp, "output", None)
        print("✅ Доступ есть. Короткий ответ модели:", repr(text))
        return 0

    except AuthenticationError as e:
        print("❌ Ошибка аутентификации (проверьте OPENAI_API_KEY):", str(e))
        if hasattr(e, "response") and e.response is not None:
            try:
                err_json = e.response.json()
                if verbose:
                    print("↪︎ Детали:", json.dumps(err_json, ensure_ascii=False, indent=2))
            except Exception:
                pass
        return 1

    except PermissionDeniedError as e:
        # Пытаемся вытащить код ошибки из JSON
        code = None
        message = str(e)
        status = getattr(e, "status_code", None)
        err_json = None
        if hasattr(e, "response") and e.response is not None:
            try:
                err_json = e.response.json()
                code = (
                    err_json.get("error", {}).get("code")
                    or err_json.get("code")
                )
                if verbose and err_json:
                    print("↪︎ Детали:", json.dumps(err_json, ensure_ascii=False, indent=2))
            except Exception:
                pass

        if code == "unsupported_country_region_territory":
            print("🚫 Региональный бан: OpenAI API недоступен с этого IP.")
            if status:
                print(f"↪︎ HTTP статус: {status}")
            if message:
                print(f"↪︎ Сообщение: {message}")
            return 2
        else:
            print("❌ PermissionDenied:", message)
            if status:
                print(f"↪︎ HTTP статус: {status}")
            if code:
                print(f"↪︎ Код ошибки: {code}")
            if verbose and err_json:
                print("↪︎ Полный JSON ошибки выше.")
            return 1

    except APIStatusError as e:
        # Любые другие 4xx/5xx
        status = getattr(e, "status_code", None)
        print("❌ APIStatusError:", str(e))
        if status:
            print(f"↪︎ HTTP статус: {status}")
        if hasattr(e, "response") and e.response is not None:
            try:
                err_json = e.response.json()
                code = err_json.get("error", {}).get("code")
                if code:
                    print(f"↪︎ Код ошибки: {code}")
                if verbose:
                    print("↪︎ Детали:", json.dumps(err_json, ensure_ascii=False, indent=2))
            except Exception:
                pass
        return 1

    except Exception as e:
        print("❌ Другая ошибка:", str(e))
        return 1


async def main():
    parser = argparse.ArgumentParser(description="Проверка доступности OpenAI API и GeoIP.")
    parser.add_argument("--model", default="gpt-4o-mini", help="Модель для тестового вызова (по умолчанию: gpt-4o-mini)")
    parser.add_argument("--timeout", type=int, default=15, help="Таймаут сетевых запросов, сек (по умолчанию: 15)")
    parser.add_argument("--verbose", action="store_true", help="Печатать расширенную диагностику")
    args = parser.parse_args()

    print("🔎 Сбор диагностики сети...")
    proxies = _env_proxies()
    if any(proxies.values()):
        print("↪︎ Обнаружены прокси из окружения:")
        for k, v in proxies.items():
            if v:
                print(f"   {k}={v}")
    else:
        print("↪︎ Переменные прокси не обнаружены.")

    try:
        info = await resolve_ip_and_geo(timeout=args.timeout)
        ip = info.get("ip")
        geo = info.get("geo") or {}
        if ip:
            print(f"🌐 Внешний IP: {ip}")
        if geo:
            country = geo.get("country")
            country_code = geo.get("country_code")
            city = geo.get("city")
            conn = (geo.get("connection") or {})
            asn = (conn.get("asn") or conn.get("asn_org") or conn.get("org"))
            print("🗺  GeoIP:",
                  f"{country} ({country_code})"
                  + (f", {city}" if city else ""))
            if asn:
                print(f"🏷  ASN/Org: {asn}")
            if args.verbose:
                print("↪︎ Полные данные GeoIP:", json.dumps(geo, ensure_ascii=False, indent=2))
    except Exception as e:
        print("⚠️ Не удалось получить GeoIP:", str(e))

    print("\n🧪 Тестовый запрос к OpenAI...")
    rc = await check_openai_region(model=args.model, timeout=args.timeout, verbose=args.verbose)

    if rc == 0:
        print("✅ Итог: доступ к OpenAI API есть.")
    elif rc == 2:
        print("🚫 Итог: региональный бан подтверждён (unsupported_country_region_territory).")
    else:
        print("❌ Итог: возникла ошибка. См. вывод выше.")

    sys.exit(rc)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nОстановлено пользователем.")
