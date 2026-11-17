"""CSRF protection for cookie-authenticated requests.

Browsers attach cookies to cross-site requests automatically, so a malicious site
could otherwise make the logged-in user's browser call our API. Browsers always
send an `Origin` header on cross-site POST/PUT/PATCH/DELETE, and a page can't fake
it, so for those methods we require one of:
  - an `X-Requested-With` header (our frontend always sends it; a cross-site HTML
    form can't set custom headers), or
  - an `Origin` we trust: the frontend, a CORS origin, or the API itself (Swagger UI), or
  - no `Origin` at all (not a browser cross-site request: curl, server-to-server, tests).

Written as plain ASGI middleware so streaming (SSE) responses pass through untouched.
"""

from urllib.parse import urlsplit

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings
from app.core.errors import error_body

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _netloc(url: str) -> str:
    return urlsplit(url).netloc.lower()


class CSRFMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        settings = get_settings()
        self.trusted = {_netloc(o) for o in [*settings.cors_origins, settings.frontend_url]}

    def _allowed(self, scope: Scope) -> bool:
        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        if headers.get("x-requested-with"):
            return True
        origin = headers.get("origin")
        if origin is None:
            return True
        # "null" (sandboxed iframes, file://) has no netloc, so it is never trusted.
        netloc = _netloc(origin)
        return netloc in self.trusted or netloc == headers.get("host", "").lower()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in SAFE_METHODS
            and not self._allowed(scope)
        ):
            response = JSONResponse(
                status_code=403,
                content=error_body("csrf_failed", "Cross-site request blocked."),
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
