from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.db.session import sync_session
from app.models import User
from app.services.demo_service import cleanup_expired_demo_users
from scripts.seed_demo import seed


@pytest.fixture(scope="module")
def seeded() -> None:
    seed(force=True)
    seed()  # second run is a no-op


async def test_demo_login_gets_a_private_copy_of_the_samples(
    seeded: None, client: AsyncClient
) -> None:
    response = await client.post("/auth/demo")

    assert response.status_code == 200
    assert response.json()["is_demo"] is True
    collections = (await client.get("/collections")).json()
    assert len(collections) == 1
    assert collections[0]["document_count"] == collections[0]["ready_count"] == 2

    conversation = (
        await client.post("/conversations", json={"collection_id": collections[0]["id"]})
    ).json()
    answer = await client.post(
        f"/conversations/{conversation['id']}/ask",
        json={"question": "How long does a queen bee live?"},
    )
    assert "event: done" in answer.text
    usage = (await client.get("/usage")).json()
    assert usage["question_limit"] == 20  # demo accounts get lower limits


async def test_each_demo_login_is_isolated(seeded: None, client: AsyncClient, app) -> None:  # type: ignore[no-untyped-def]
    from tests.conftest import make_client

    await client.post("/auth/demo")
    first = (await client.get("/collections")).json()[0]["id"]
    async with make_client(app) as other:
        await other.post("/auth/demo")
        assert (await other.get(f"/collections/{first}")).status_code == 404


async def test_expired_demo_users_are_cleaned_up(seeded: None, client: AsyncClient) -> None:
    me = (await client.post("/auth/demo")).json()
    with sync_session() as db:
        db.execute(
            update(User)
            .where(User.id == me["id"])
            .values(created_at=datetime.now(UTC) - timedelta(days=2))
        )
        db.commit()
        deleted = cleanup_expired_demo_users(db)
        still_there = db.scalar(select(User).where(User.id == me["id"]))

    assert deleted >= 1
    assert still_there is None
