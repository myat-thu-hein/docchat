"""Every error, whatever raised it, must come back as {"error": {"code", "message"}}."""

from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, Field

from app.core.errors import NotFoundError, register_error_handlers


class _Payload(BaseModel):
    name: str = Field(min_length=1)


def _make_app() -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)
    router = APIRouter()

    @router.get("/missing")
    async def missing() -> None:
        raise NotFoundError("Collection not found")

    @router.post("/validate")
    async def validate(payload: _Payload) -> _Payload:
        return payload

    @router.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    app.include_router(router)
    return app


async def _client() -> AsyncClient:
    transport = ASGITransport(app=_make_app(), raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_app_error_uses_standard_shape() -> None:
    async with await _client() as client:
        response = await client.get("/missing")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Collection not found"}}


async def test_unknown_route_uses_standard_shape() -> None:
    async with await _client() as client:
        response = await client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_validation_error_names_the_field() -> None:
    async with await _client() as client:
        response = await client.post("/validate", json={"name": ""})

    body = response.json()
    assert response.status_code == 422
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"].startswith("name:")
    assert body["error"]["details"][0]["field"] == "name"


async def test_unexpected_error_hides_internals() -> None:
    async with await _client() as client:
        response = await client.get("/boom")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text
