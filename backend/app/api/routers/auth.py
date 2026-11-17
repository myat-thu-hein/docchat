import secrets
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.core.security import (
    REFRESH_COOKIE,
    clear_auth_cookies,
    set_auth_cookies,
)
from app.schemas.auth import (
    AuthConfigOut,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserOut,
)
from app.services import google_oauth
from app.services.auth_service import AuthService, to_user_out
from app.services.demo_service import DemoService

router = APIRouter(prefix="/auth", tags=["auth"])
auth_limit = Depends(rate_limit("auth", lambda: get_settings().auth_rate_limit_per_minute))


@router.get("/config", response_model=AuthConfigOut, summary="Which sign-in methods are on")
async def auth_config() -> AuthConfigOut:
    return AuthConfigOut(google_enabled=get_settings().google_enabled)


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[auth_limit],
    summary="Create an account and sign in",
)
async def register(data: RegisterRequest, response: Response, db: DbSession) -> UserOut:
    user = await AuthService(db).register(data)
    set_auth_cookies(response, user.id, user.token_version)
    return to_user_out(user)


@router.post("/login", response_model=UserOut, dependencies=[auth_limit], summary="Sign in")
async def login(data: LoginRequest, response: Response, db: DbSession) -> UserOut:
    user = await AuthService(db).login(data)
    set_auth_cookies(response, user.id, user.token_version)
    return to_user_out(user)


@router.post(
    "/refresh",
    response_model=UserOut,
    summary="Swap the refresh-token cookie for fresh tokens",
)
async def refresh(
    response: Response,
    db: DbSession,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> UserOut:
    try:
        user = await AuthService(db).user_from_refresh_token(refresh_token)
    except AppError:
        clear_auth_cookies(response)
        raise
    set_auth_cookies(response, user.id, user.token_version)
    return to_user_out(user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out everywhere (invalidates all tokens)",
)
async def logout(
    db: DbSession,
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> Response:
    await AuthService(db).logout(refresh_token)
    out = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(out)
    return out


@router.get("/me", response_model=UserOut, summary="The signed-in user")
async def me(user: CurrentUser) -> UserOut:
    return to_user_out(user)


@router.patch("/me", response_model=UserOut, summary="Update your profile")
async def update_me(data: UpdateProfileRequest, user: CurrentUser, db: DbSession) -> UserOut:
    return to_user_out(await AuthService(db).update_profile(user, data.full_name))


@router.post(
    "/demo",
    response_model=UserOut,
    dependencies=[auth_limit],
    summary="Sign in to a fresh demo account with sample documents",
)
async def demo_login(response: Response, db: DbSession) -> UserOut:
    user = await DemoService(db).create_demo_user()
    set_auth_cookies(response, user.id, user.token_version)
    return to_user_out(user)


# --- Google OAuth ---


@router.get("/google/login", summary="Start 'Sign in with Google' (browser redirect)")
async def google_login(request: Request) -> RedirectResponse:
    settings = get_settings()
    if not settings.google_enabled:
        return RedirectResponse(f"{settings.frontend_url}/login?error=google_not_configured")
    state = secrets.token_urlsafe(24)
    response = RedirectResponse(google_oauth.authorization_url(state))
    # SameSite=Lax: sent on Google's top-level redirect back to us, never cross-site POSTs.
    response.set_cookie(
        google_oauth.STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.get(
    "/google/callback",
    summary="Google redirects here after sign-in",
    dependencies=[auth_limit],
)
async def google_callback(
    request: Request,
    db: DbSession,
    code: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    error: Annotated[str | None, Query()] = None,
) -> RedirectResponse:
    settings = get_settings()
    failure = RedirectResponse(f"{settings.frontend_url}/login?error=google_failed")
    failure.delete_cookie(google_oauth.STATE_COOKIE, path="/")
    expected_state = request.cookies.get(google_oauth.STATE_COOKIE)
    if (
        error
        or not code
        or not state
        or not expected_state
        or not secrets.compare_digest(state, expected_state)
    ):
        return failure
    try:
        profile = await google_oauth.fetch_profile(code)
    except google_oauth.GoogleAuthError:
        return failure

    user = await AuthService(db).upsert_google_user(
        sub=profile.sub, email=profile.email, name=profile.name, picture=profile.picture
    )
    response = RedirectResponse(f"{settings.frontend_url}/dashboard")
    response.delete_cookie(google_oauth.STATE_COOKIE, path="/")
    set_auth_cookies(response, user.id, user.token_version)
    return response
