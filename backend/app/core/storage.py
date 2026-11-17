"""S3-compatible object storage (MinIO locally, AWS S3 or Cloudflare R2 in production).

Only the endpoint URL and credentials differ between providers, so one boto3
client covers all three.
"""

import logging
from collections.abc import Iterator
from functools import lru_cache
from typing import TYPE_CHECKING, BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings

if TYPE_CHECKING:  # type stubs are a dev dependency only
    from mypy_boto3_s3 import S3Client

logger = logging.getLogger(__name__)


@lru_cache
def get_s3_client() -> "S3Client":
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url or None,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        region_name=settings.s3_region,
        # Path-style URLs (http://host/bucket/key) work with MinIO and R2.
        config=Config(
            s3={"addressing_style": "path"},
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=3,
            read_timeout=30,
        ),
    )


def _bucket() -> str:
    return get_settings().s3_bucket


def ensure_bucket() -> None:
    """Create the bucket if it doesn't exist yet. Safe to call on every startup."""
    client = get_s3_client()
    try:
        client.head_bucket(Bucket=_bucket())
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in {"404", "NoSuchBucket", "NotFound"}:
            raise
        client.create_bucket(Bucket=_bucket())
        logger.info("Created storage bucket %r", _bucket())


def check_bucket() -> bool:
    try:
        get_s3_client().head_bucket(Bucket=_bucket())
        return True
    except Exception:
        logger.exception("Storage health check failed")
        return False


def upload_file(key: str, fileobj: BinaryIO, content_type: str) -> None:
    get_s3_client().upload_fileobj(fileobj, _bucket(), key, ExtraArgs={"ContentType": content_type})


def download_bytes(key: str) -> bytes:
    return get_s3_client().get_object(Bucket=_bucket(), Key=key)["Body"].read()


def stream_object(key: str, chunk_size: int = 64 * 1024) -> Iterator[bytes]:
    body = get_s3_client().get_object(Bucket=_bucket(), Key=key)["Body"]
    try:
        yield from body.iter_chunks(chunk_size)
    finally:
        body.close()


def copy_object(source_key: str, dest_key: str) -> None:
    get_s3_client().copy_object(
        Bucket=_bucket(), Key=dest_key, CopySource={"Bucket": _bucket(), "Key": source_key}
    )


def delete_objects(keys: list[str]) -> None:
    """Best effort: a leftover file is harmless, a failed request must not break deletes."""
    client = get_s3_client()
    for start in range(0, len(keys), 1000):
        batch = keys[start : start + 1000]
        try:
            client.delete_objects(
                Bucket=_bucket(), Delete={"Objects": [{"Key": k} for k in batch], "Quiet": True}
            )
        except Exception:
            logger.exception("Failed to delete %d storage objects", len(batch))
