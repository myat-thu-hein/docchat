"""Test fixtures.

- PostgreSQL + pgvector and Redis are real services (DATABASE_URL / REDIS_URL), with
  the schema migrated by `alembic upgrade head` beforehand. In CI they're service containers.
- S3 is faked with moto's in-process server, so tests never need MinIO or AWS.
- Embeddings, re-ranking and the LLM use deterministic offline fakes (no downloads, no keys).
- Celery runs tasks inline, so uploads go through the real processing pipeline.

Environment variables are set at import time, before any app module caches settings.
"""

import os
import socket
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


S3_PORT = _free_port()
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "S3_ENDPOINT_URL": f"http://127.0.0.1:{S3_PORT}",
        "S3_ACCESS_KEY_ID": "test",
        "S3_SECRET_ACCESS_KEY": "test",
        "S3_BUCKET": "docchat-test",
        "EMBEDDING_PROVIDER": "fake",
        "LLM_PROVIDER": "fake",
        "AUTH_RATE_LIMIT_PER_MINUTE": "100000",
        "ASK_RATE_LIMIT_PER_MINUTE": "100000",
        "LOG_LEVEL": "WARNING",
    }
)

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from moto.server import ThreadedMotoServer  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.storage import ensure_bucket  # noqa: E402
from app.db.session import get_sync_engine  # noqa: E402
from app.main import create_app  # noqa: E402

SEED_DIR = Path(__file__).resolve().parent.parent / "seed_data"
HANDBOOK_PDF = SEED_DIR / "northwind-employee-handbook.pdf"
BEES_PDF = SEED_DIR / "honeybee-field-guide.pdf"


@pytest.fixture(scope="session", autouse=True)
def _services() -> Iterator[None]:
    """Start fake S3 and wipe data left over from previous test runs."""
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=S3_PORT)
    server.start()
    ensure_bucket()
    with get_sync_engine().begin() as conn:
        conn.execute(text("TRUNCATE users CASCADE"))
    import redis

    client = redis.Redis.from_url(get_settings().redis_url)
    for key in client.scan_iter("ratelimit:*"):
        client.delete(key)
    yield
    server.stop()


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    """The live settings object; attribute changes are undone after each test."""
    s = get_settings()

    class _Proxy:
        def __getattr__(self, name: str) -> object:
            return getattr(s, name)

        def __setattr__(self, name: str, value: object) -> None:
            monkeypatch.setattr(s, name, value)

    return _Proxy()  # type: ignore[return-value]


@pytest.fixture(scope="session")
def app() -> FastAPI:
    return create_app()


def make_client(app: FastAPI, ip: str = "127.0.0.1") -> AsyncClient:
    transport = ASGITransport(app=app, client=(ip, 1234))
    return AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Requested-With": "XMLHttpRequest"},
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with make_client(app) as ac:
        yield ac


async def register(
    client: AsyncClient, email: str | None = None, password: str = "correct-horse-1"
) -> dict:  # type: ignore[type-arg]
    email = email or f"user-{uuid.uuid4().hex[:10]}@example.com"
    response = await client.post(
        "/auth/register", json={"email": email, "password": password, "full_name": "Test User"}
    )
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


@pytest.fixture
async def user_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A client signed in as a brand-new user."""
    async with make_client(app) as ac:
        await register(ac)
        yield ac


async def create_collection(client: AsyncClient, name: str | None = None) -> dict:  # type: ignore[type-arg]
    response = await client.post(
        "/collections", json={"name": name or f"Col {uuid.uuid4().hex[:6]}"}
    )
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


async def upload(
    client: AsyncClient,
    collection_id: str,
    path: Path | None = None,
    *,
    name: str | None = None,
    data: bytes | None = None,
) -> dict:  # type: ignore[type-arg]
    content = data if data is not None else path.read_bytes()  # type: ignore[union-attr]
    filename = name or path.name  # type: ignore[union-attr]
    response = await client.post(
        f"/collections/{collection_id}/documents", files={"file": (filename, content)}
    )
    assert response.status_code == 202, response.text
    return response.json()  # type: ignore[no-any-return]


@pytest.fixture(autouse=True)
def _fresh_health_cache() -> None:
    """/health reuses its storage result for a while; every test starts fresh."""
    from app.api.routers import health

    health._storage_cache.clear()
