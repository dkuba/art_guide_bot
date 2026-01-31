# /misc/s3_check_selectel.py
import os
import sys
import uuid
from datetime import datetime
from typing import Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()  # читает .env если он есть

def env(name: str, default: Optional[str] = None) -> str:
    v = os.getenv(name, default)
    if v is None:
        print(f"❌ missing env: {name}")
        sys.exit(2)
    return v

ENDPOINT = env("S3_ENDPOINT_URL", "https://s3.ru-7.storage.selcloud.ru")
REGION   = env("S3_REGION_NAME", "ru-7")
BUCKET   = env("S3_BUCKET")  # например: artivo   (НЕ artivo.s3.ru-7.storage.selcloud.ru)
AK       = env("S3_ACCESS_KEY_ID")
SK       = env("S3_SECRET_ACCESS_KEY")
ADDR     = os.getenv("S3_ADDRESSING_STYLE", "path")  # path|virtual
VERIFY   = os.getenv("S3_VERIFY_SSL", "true").lower() not in {"0","false","no"}

cfg = Config(
    signature_version="s3v4",
    s3={"addressing_style": ADDR}
)

s3 = boto3.client(
    "s3",
    endpoint_url=ENDPOINT,
    region_name=REGION,
    aws_access_key_id=AK,
    aws_secret_access_key=SK,
    verify=VERIFY,
    config=cfg,
)

def ensure_bucket():
    try:
        s3.head_bucket(Bucket=BUCKET)
        print(f"✅ bucket exists: {BUCKET}")
        return
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code")
        print(f"ℹ️ head_bucket error: {code}, trying to create…")
        # В Selectel бакеты обычно создаются в панели. Попробуем на всякий:
        try:
            s3.create_bucket(
                Bucket=BUCKET,
                CreateBucketConfiguration={"LocationConstraint": REGION},
            )
            print(f"✅ created bucket: {BUCKET}")
        except ClientError as ce:
            print("⚠️ could not create bucket (это нормально для Selectel, если создание запрещено API):", ce)
            print("   → Убедитесь, что бакет создан в панели и имя указано как короткое (например, 'artivo').")

def put_and_get_object(key: str, data: bytes, content_type: str):
    print(f"\n→ uploading {key} ({len(data)} bytes, {content_type}) …")
    s3.put_object(Bucket=BUCKET, Key=key, Body=data, ContentType=content_type)
    print("   uploaded.")

    print("→ downloading back …")
    obj = s3.get_object(Bucket=BUCKET, Key=key)
    body = obj["Body"].read()
    print(f"   got {len(body)} bytes, first 8 bytes: {body[:8]!r}")

    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": BUCKET, "Key": key},
        ExpiresIn=3600,
    )
    print(f"🔗 presigned GET (1h): {url}")

def main():
    print(f"endpoint={ENDPOINT}, region={REGION}, bucket={BUCKET}, addressing={ADDR}, verify_ssl={VERIFY}")
    ensure_bucket()

    # 1) простой txt
    key_txt = f"health/hello-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}.txt"
    data_txt = f"Hello Selectel S3! {datetime.utcnow().isoformat()}Z\n".encode("utf-8")
    put_and_get_object(key_txt, data_txt, "text/plain")

    # 2) тестовый ogg (фиктивные байты с заголовком 'OggS' для правдоподобия)
    key_ogg = f"audio/test-{uuid.uuid4().hex}.ogg"
    fake_ogg = b"OggS" + os.urandom(256)  # это не валидный аудио-файл, но сойдёт для smoke-теста S3
    put_and_get_object(key_ogg, fake_ogg, "audio/ogg")

    print("\n✅ done")

if __name__ == "__main__":
    main()
