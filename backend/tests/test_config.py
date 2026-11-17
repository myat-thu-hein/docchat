"""Settings must parse the way people actually write .env files and dashboard variables."""

import pytest

from app.core.config import Settings


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("http://localhost:3000", ["http://localhost:3000"]),
        ("https://a.example, https://b.example", ["https://a.example", "https://b.example"]),
        ('["https://a.example"]', ["https://a.example"]),
    ],
)
def test_cors_origins_from_env(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: list[str]
) -> None:
    monkeypatch.setenv("CORS_ORIGINS", raw)

    assert Settings().cors_origins == expected


def test_empty_values_fall_back_to_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    monkeypatch.setenv("MODEL_CACHE_DIR", "")
    monkeypatch.setenv("CHUNK_SIZE_TOKENS", "")

    settings = Settings()

    assert settings.google_client_id is None
    assert settings.model_cache_dir is None
    assert settings.chunk_size_tokens == 450


def test_production_rejects_the_dev_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_rate_limit_works_without_redis_in_inline_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    from app.core import rate_limit
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "background_mode", "inline")
    results = [asyncio.run(rate_limit.hit("test-inline", 2, 60)) for _ in range(3)]

    assert results[:2] == [None, None]
    assert results[2] is not None


@pytest.mark.parametrize(
    "raw",
    [
        "postgresql://u:p@ep-cool-123.aws.neon.tech/neondb?sslmode=require",
        "postgres://u:p@ep-cool-123.aws.neon.tech/neondb?sslmode=require",
    ],
)
def test_plain_database_urls_get_the_psycopg_driver(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", raw)

    assert (
        Settings().database_url
        == "postgresql+psycopg://u:p@ep-cool-123.aws.neon.tech/neondb?sslmode=require"
    )
