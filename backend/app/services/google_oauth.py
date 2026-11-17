"""Google sign-in with the OAuth 2.0 authorization-code flow.

1. /auth/google/login redirects to Google with a random `state` (also stored in a cookie).
2. Google redirects back to /auth/google/callback?code=...&state=...
3. We check `state` matches the cookie (blocks login-CSRF), swap the code for an
   access token, and read the user's verified email from Google's userinfo endpoint.
"""

from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
STATE_COOKIE = "docchat_oauth_state"


class GoogleAuthError(AppError):
    code = "google_auth_failed"


@dataclass(frozen=True)
class GoogleProfile:
    sub: str
    email: str
    name: str | None
    picture: str | None


def authorization_url(state: str) -> str:
    settings = get_settings()
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


async def fetch_profile(code: str) -> GoogleProfile:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=10) as client:
        token_response = await client.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_response.status_code != 200:
            raise GoogleAuthError("Google sign-in failed while exchanging the code.")
        access_token = token_response.json().get("access_token")
        info_response = await client.get(
            USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
        )
        if info_response.status_code != 200:
            raise GoogleAuthError("Couldn't read your Google profile.")
        info = info_response.json()

    if not info.get("email") or not info.get("email_verified"):
        raise GoogleAuthError("Your Google account has no verified email address.")
    return GoogleProfile(
        sub=str(info["sub"]),
        email=str(info["email"]).lower(),
        name=info.get("name"),
        picture=info.get("picture"),
    )
