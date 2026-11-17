import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import auth, collections, conversations, documents, health, usage
from app.core.config import get_settings
from app.core.csrf import CSRFMiddleware
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.db.session import get_async_engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    from fastapi.concurrency import run_in_threadpool

    from app.workers.background import resume_unfinished_jobs

    try:
        await run_in_threadpool(resume_unfinished_jobs)
    except Exception:  # the database may not be ready yet; never block startup
        logging.getLogger(__name__).warning("Couldn't resume unfinished jobs", exc_info=True)
    yield
    await get_async_engine().dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Upload documents and ask questions about them, with cited answers.\n\n"
            "Auth uses httpOnly cookies. State-changing requests need the header "
            "`X-Requested-With: XMLHttpRequest` (CSRF protection)."
        ),
        lifespan=lifespan,
    )
    # Middleware added last runs first: CORS must wrap CSRF so even rejections carry CORS headers.
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,  # needed for the httpOnly auth cookies
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    for router in (
        health.router,
        auth.router,
        collections.router,
        documents.router,
        conversations.router,
        usage.router,
    ):
        app.include_router(router)
    return app


app = create_app()
