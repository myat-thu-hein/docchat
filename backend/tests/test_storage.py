from app.core.config import get_settings
from app.core.storage import check_bucket, ensure_bucket, get_s3_client


def test_ensure_bucket_is_idempotent() -> None:
    ensure_bucket()
    ensure_bucket()  # second call must not fail

    assert check_bucket()


def test_bucket_round_trip() -> None:
    client = get_s3_client()
    bucket = get_settings().s3_bucket

    client.put_object(Bucket=bucket, Key="hello.txt", Body=b"hi")
    body = client.get_object(Bucket=bucket, Key="hello.txt")["Body"].read()

    assert body == b"hi"
