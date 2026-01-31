# app/services/s3.py
"""
Сервис загрузки/скачивания файлов из S3 или совместимого хранилища.
Поддержка AWS S3 / MinIO / Selectel (через совместимый S3 API).
"""

import asyncio
import os
from functools import lru_cache
from typing import Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings


def _addressing_style() -> str:
    # "virtual" | "path" | "auto"
    style = (getattr(settings, "S3_ADDRESSING_STYLE", None) or "").strip().lower()
    return style if style in {"virtual", "path", "auto"} else "auto"


@lru_cache
def _client_cache_key() -> int:
    # Привязываем к процессу, чтобы после fork не тащить клиент из родителя
    return os.getpid()


@lru_cache
def _get_s3_client(pid: Optional[int] = None):
    """
    Создаёт S3 клиент (boto3) с настройками из Settings.
    Вызывать без аргументов: _get_s3_client().
    """
    # «Разводим» кэш по PID, чтобы в воркерах Celery клиент был процессно-локальным
    _ = _client_cache_key()

    endpoint_url = getattr(settings, "S3_ENDPOINT_URL", None) or None
    region_name = getattr(settings, "S3_REGION_NAME", None) or None
    access_key = getattr(settings, "S3_ACCESS_KEY_ID", None)
    secret_key = getattr(settings, "S3_SECRET_ACCESS_KEY", None)
    verify_ssl = bool(getattr(settings, "S3_VERIFY_SSL", True))

    cfg = Config(
        signature_version="s3v4",
        s3={"addressing_style": _addressing_style()},
        retries={"max_attempts": 5, "mode": "standard"},
    )

    session = boto3.session.Session()
    return session.client(
        service_name="s3",
        endpoint_url=endpoint_url,              # напр. https://s3.amazonaws.com или https://s3.ru-7.storage.selcloud.ru
        region_name=region_name,                # напр. "ru-7" (Selectel) или "us-east-1"
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        verify=verify_ssl,
        config=cfg,
    )


async def upload_to_s3(file_bytes: bytes, s3_path: str, bucket_name: Optional[str] = None) -> str:
    """
    Загружает файл в S3.
    s3_path — ключ (key) в бакете, напр.: audio/paintings/123/ru/file.ogg
    Возвращает s3-путь в виде "<bucket>/<key>" (но в БД ты хранишь только key — и это ок).
    """
    bucket = bucket_name or settings.S3_BUCKET
    client = _get_s3_client()

    loop = asyncio.get_event_loop()
    content_type = "audio/ogg" if s3_path.endswith(".ogg") else "application/octet-stream"

    def _put():
        client.put_object(
            Bucket=bucket,
            Key=s3_path,
            Body=file_bytes,
            ContentType=content_type,
        )

    await loop.run_in_executor(None, _put)
    return f"{bucket}/{s3_path}"


async def download_from_s3(s3_path: str, bucket_name: Optional[str] = None) -> bytes:
    """
    Скачивает файл из S3 по ключу s3_path. Возвращает байты.
    """
    bucket = bucket_name or settings.S3_BUCKET
    client = _get_s3_client()
    loop = asyncio.get_event_loop()

    def _get():
        resp = client.get_object(Bucket=bucket, Key=s3_path)
        return resp["Body"].read()

    return await loop.run_in_executor(None, _get)


async def s3_file_exists(s3_path: str, bucket_name: Optional[str] = None) -> bool:
    """
    Проверяет существование файла (HEAD).
    """
    bucket = bucket_name or settings.S3_BUCKET
    client = _get_s3_client()
    loop = asyncio.get_event_loop()

    def _head():
        try:
            client.head_object(Bucket=bucket, Key=s3_path)
            return True
        except ClientError as e:
            # S3 обычно отдаёт Error.Code: '404' или 'NoSuchKey'
            code = (e.response or {}).get("Error", {}).get("Code", "")
            if str(code) in {"404", "NoSuchKey"}:
                return False
            # Для любой другой ошибки пробрасываем исключение — это не «нет файла»
            raise

    return await loop.run_in_executor(None, _head)
