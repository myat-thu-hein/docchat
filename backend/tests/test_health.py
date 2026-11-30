import pytest
from httpx import AsyncClient

from app.api.routers import health


async def test_health_reports_all_services_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "pgvector": "ok",
        "redis": "ok",
        "storage": "ok",
    }


async def test_health_returns_503_when_a_service_is_down(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "check_bucket", lambda: False)

    response = await client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "error"
    assert response.json()["storage"] == "error"
    assert response.json()["database"] == "ok"


async def test_openapi_docs_are_served(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    assert "/health" in response.json()["paths"]


async def test_liveness_check_touches_nothing(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> bool:
        raise AssertionError("storage must not be called")

    monkeypatch.setattr(health, "check_bucket", fail)
    response = await client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_storage_check_is_reused_between_health_calls(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(health, "check_bucket", lambda: calls.append(1) or True)

    for _ in range(5):
        assert (await client.get("/health")).json()["storage"] == "ok"
    assert len(calls) == 1  # one bucket request, not five
