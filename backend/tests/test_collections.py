from fastapi import FastAPI
from httpx import AsyncClient

from tests.conftest import create_collection, make_client, register


async def test_collection_crud(user_client: AsyncClient) -> None:
    created = await create_collection(user_client, "Thesis papers")
    assert created["document_count"] == 0

    listed = (await user_client.get("/collections")).json()
    assert [c["name"] for c in listed] == ["Thesis papers"]

    updated = await user_client.patch(
        f"/collections/{created['id']}", json={"name": "Thesis", "description": "Chapter 2 sources"}
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Chapter 2 sources"

    assert (await user_client.delete(f"/collections/{created['id']}")).status_code == 204
    assert (await user_client.get(f"/collections/{created['id']}")).status_code == 404


async def test_collection_names_are_unique_per_user(app: FastAPI, user_client: AsyncClient) -> None:
    await create_collection(user_client, "Lecture notes")

    duplicate = await user_client.post("/collections", json={"name": "lecture NOTES"})
    assert duplicate.status_code == 409

    async with make_client(app) as other:
        await register(other)
        assert (await other.post("/collections", json={"name": "Lecture notes"})).status_code == 201


async def test_collection_validation(user_client: AsyncClient) -> None:
    assert (await user_client.post("/collections", json={"name": "   "})).status_code == 422
    assert (await user_client.post("/collections", json={"name": "x" * 101})).status_code == 422


async def test_users_cannot_see_each_others_collections(
    app: FastAPI, user_client: AsyncClient
) -> None:
    mine = await create_collection(user_client)

    async with make_client(app) as other:
        await register(other)
        assert (await other.get(f"/collections/{mine['id']}")).status_code == 404
        assert (await other.delete(f"/collections/{mine['id']}")).status_code == 404
        assert (await other.get("/collections")).json() == []


async def test_collections_require_auth(client: AsyncClient) -> None:
    assert (await client.get("/collections")).status_code == 401
