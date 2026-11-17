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
