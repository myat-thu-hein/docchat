import uuid
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.core.config import Settings
from app.core.security import ACCESS_COOKIE, REFRESH_COOKIE, create_token, decode_token
from app.services import google_oauth
from tests.conftest import make_client, register


async def test_register_signs_in_with_httponly_cookies(client: AsyncClient) -> None:
    response = await client.post(
        "/auth/register",
        json={"email": "  Alice@Example.com ", "password": "correct-horse-1", "full_name": "Alice"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "alice@example.com"  # normalized
    assert body["has_password"] is True and body["google_linked"] is False
    set_cookie = response.headers.get_list("set-cookie")
    assert any(c.startswith(f"{ACCESS_COOKIE}=") and "HttpOnly" in c for c in set_cookie)
    assert any(c.startswith(f"{REFRESH_COOKIE}=") and "HttpOnly" in c for c in set_cookie)
    assert (await client.get("/auth/me")).json()["email"] == "alice@example.com"


async def test_register_rejects_duplicate_email(client: AsyncClient) -> None:
    email = f"dup-{uuid.uuid4().hex[:6]}@example.com"
    await register(client, email)

    response = await client.post(
        "/auth/register", json={"email": email.upper(), "password": "another-pass-1"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"email": "not-an-email", "password": "long-enough-1"}, "email"),
        ({"email": "a@example.com", "password": "short"}, "password"),
        ({"email": "a@example.com", "password": "ü" * 40}, "password"),  # > 72 bytes
    ],
)
async def test_register_validates_input(client: AsyncClient, payload: dict, field: str) -> None:  # type: ignore[type-arg]
    response = await client.post("/auth/register", json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


async def test_login_success_and_failure(app: FastAPI) -> None:
    email = f"login-{uuid.uuid4().hex[:6]}@example.com"
    async with make_client(app) as setup:
        await register(setup, email, password="right-password-1")

    async with make_client(app) as client:
        wrong = await client.post(
            "/auth/login", json={"email": email, "password": "wrong-password"}
        )
        unknown = await client.post(
            "/auth/login", json={"email": "nobody@example.com", "password": "x"}
        )
        right = await client.post(
            "/auth/login", json={"email": email, "password": "right-password-1"}
        )

        assert wrong.status_code == unknown.status_code == 401
        # Same message for both: doesn't reveal which emails exist.
        assert wrong.json() == unknown.json()
        assert right.status_code == 200
        assert (await client.get("/auth/me")).status_code == 200


async def test_me_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


async def test_refresh_issues_new_access_token(user_client: AsyncClient) -> None:
    user_client.cookies.delete(ACCESS_COOKIE)
    assert (await user_client.get("/auth/me")).status_code == 401

    response = await user_client.post("/auth/refresh")

    assert response.status_code == 200
    assert (await user_client.get("/auth/me")).status_code == 200


async def test_refresh_rejects_invalid_token(client: AsyncClient) -> None:
    client.cookies.set(REFRESH_COOKIE, "garbage")

    response = await client.post("/auth/refresh")

    assert response.status_code == 401


async def test_access_token_cannot_be_used_as_refresh_token(user_client: AsyncClient) -> None:
    access = user_client.cookies.get(ACCESS_COOKIE)
    assert access is not None
    user_client.cookies.set(REFRESH_COOKIE, access)

    assert (await user_client.post("/auth/refresh")).status_code == 401


async def test_logout_invalidates_old_tokens_everywhere(
    app: FastAPI, user_client: AsyncClient
) -> None:
    stolen_access = user_client.cookies.get(ACCESS_COOKIE)
    stolen_refresh = user_client.cookies.get(REFRESH_COOKIE)

    response = await user_client.post("/auth/logout")

    assert response.status_code == 204
    async with make_client(app) as attacker:
        attacker.cookies.set(ACCESS_COOKIE, stolen_access or "")
        attacker.cookies.set(REFRESH_COOKIE, stolen_refresh or "")
        assert (await attacker.get("/auth/me")).status_code == 401
        assert (await attacker.post("/auth/refresh")).status_code == 401


async def test_update_profile(user_client: AsyncClient) -> None:
    response = await user_client.patch("/auth/me", json={"full_name": "  New Name "})

    assert response.status_code == 200
    assert response.json()["full_name"] == "New Name"


def test_tokens_are_typed_and_tamper_proof() -> None:
    user_id = uuid.uuid4()
    token = create_token(user_id, 3, "access")

    payload = decode_token(token, "access")
    assert payload is not None and payload.user_id == user_id and payload.version == 3
    assert decode_token(token, "refresh") is None
    assert decode_token(token[:-2] + "xx", "access") is None


async def test_auth_endpoints_are_rate_limited(app: FastAPI, settings: Settings) -> None:
    settings.auth_rate_limit_per_minute = 3
    async with make_client(
        app, ip=f"10.9.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"
    ) as client:
        statuses = [
            (
                await client.post("/auth/login", json={"email": "x@example.com", "password": "x"})
            ).status_code
            for _ in range(5)
        ]

    assert statuses[:3] == [401, 401, 401]
    assert statuses[3:] == [429, 429]


async def test_csrf_blocks_cross_site_requests(app: FastAPI) -> None:
    transport_client = make_client(app)
    transport_client.headers.pop("X-Requested-With")
    async with transport_client as client:
        evil = await client.post(
            "/auth/login",
            json={"email": "a@b.co", "password": "x"},
            headers={"Origin": "https://evil.example"},
        )
        trusted = await client.post(
            "/auth/login",
            json={"email": "a@b.co", "password": "x"},
            headers={"Origin": "http://localhost:3000"},
        )

    assert evil.status_code == 403
    assert evil.json()["error"]["code"] == "csrf_failed"
    assert trusted.status_code == 401  # passed CSRF, failed login


# --- Google OAuth ---


async def test_google_login_redirects_with_error_when_not_configured(client: AsyncClient) -> None:
    response = await client.get("/auth/google/login")

    assert response.status_code == 307
    assert response.headers["location"].endswith("/login?error=google_not_configured")


@pytest.fixture
def google_on(settings: Settings) -> None:
    settings.google_client_id = "client-id"
    settings.google_client_secret = "client-secret"


async def test_google_login_redirects_to_google_with_state(
    client: AsyncClient, google_on: None
) -> None:
    response = await client.get("/auth/google/login")

    location = urlsplit(response.headers["location"])
    params = parse_qs(location.query)
    assert location.netloc == "accounts.google.com"
    assert params["client_id"] == ["client-id"]
    assert params["state"][0] == client.cookies.get(google_oauth.STATE_COOKIE)


async def test_google_callback_rejects_state_mismatch(client: AsyncClient, google_on: None) -> None:
    await client.get("/auth/google/login")

    response = await client.get("/auth/google/callback", params={"code": "c", "state": "forged"})

    assert response.headers["location"].endswith("/login?error=google_failed")
    assert (await client.get("/auth/me")).status_code == 401


async def test_google_callback_creates_then_links_user(
    app: FastAPI, google_on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = f"g-{uuid.uuid4().hex[:6]}@gmail.com"
    sub = uuid.uuid4().hex

    async def fake_profile(code: str) -> google_oauth.GoogleProfile:
        return google_oauth.GoogleProfile(sub=sub, email=email, name="G User", picture=None)

    monkeypatch.setattr(google_oauth, "fetch_profile", fake_profile)

    for _ in range(2):  # second sign-in must find the same user, not create another
        async with make_client(app) as client:
            await client.get("/auth/google/login")
            state = client.cookies.get(google_oauth.STATE_COOKIE)
            response = await client.get(
                "/auth/google/callback", params={"code": "c", "state": state}
            )

            assert response.headers["location"].endswith("/dashboard")
            me = (await client.get("/auth/me")).json()
            assert (
                me["email"] == email and me["google_linked"] is True and me["has_password"] is False
            )

    async with make_client(app) as client:
        response = await client.post("/auth/login", json={"email": email, "password": "anything"})
        assert response.json()["error"]["code"] == "use_google"
