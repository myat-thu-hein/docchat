"""Run background jobs either on Celery (separate worker) or inside the API process.

BACKGROUND_MODE=celery  (default) Jobs go through Redis to the Celery worker. Best for
                        production with a paid plan: uploads never slow the API down.
BACKGROUND_MODE=inline  Jobs run in a background thread of the API itself. No worker
                        and no Redis needed, which fits free hosting (one small service).
                        Jobs interrupted by a restart are picked up again at startup.
"""

import logging
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import sync_session
from app.models import Document, DocumentStatus

logger = logging.getLogger(__name__)

# One thread: embedding is CPU-heavy, and free instances have a fraction of a CPU.
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="docchat-jobs")
UNFINISHED = (DocumentStatus.QUEUED, DocumentStatus.PARSING, DocumentStatus.EMBEDDING)


def is_inline() -> bool:
    return get_settings().background_mode == "inline"


def _process(document_id: uuid.UUID) -> None:
    from app.services.processing import process_document

    try:
        with sync_session() as db:
            process_document(db, document_id)
    except Exception:
        logger.exception("Background processing crashed for %s", document_id)


def _cleanup() -> None:
    from app.services.demo_service import cleanup_expired_demo_users

    try:
        with sync_session() as db:
            cleanup_expired_demo_users(db)
    except Exception:
        logger.exception("Demo cleanup failed")


def submit_processing(document_id: uuid.UUID) -> None:
    if is_inline():
        _executor.submit(_process, document_id)
        return
    from app.workers.tasks import process_document_task

    process_document_task.delay(str(document_id))


def submit_demo_cleanup() -> None:
    try:
        if is_inline():
            _executor.submit(_cleanup)
            return
        from app.workers.tasks import cleanup_demo_users_task

        cleanup_demo_users_task.delay()
    except Exception:
        logger.warning("Couldn't schedule demo cleanup", exc_info=True)


def resume_unfinished_jobs() -> int:
    """Inline mode: re-queue documents whose processing was cut off by a restart."""
    if not is_inline():
        return 0
    with sync_session() as db:
        ids = list(db.scalars(select(Document.id).where(Document.status.in_(UNFINISHED))))
    for document_id in ids:
        _executor.submit(_process, document_id)
    if ids:
        logger.info("Resumed processing for %d unfinished documents", len(ids))
    return len(ids)
