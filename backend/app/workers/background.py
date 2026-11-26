"""Run background jobs either on Celery (separate worker) or inside the API process.

BACKGROUND_MODE=celery  (default) Jobs go through Redis to the Celery worker. Best for
                        production with a paid plan: uploads never slow the API down.
BACKGROUND_MODE=inline  Jobs run in a background thread of the API itself. No worker
                        and no Redis needed, which fits free hosting (one small service).
                        Queued jobs are picked up again at startup; jobs cut off
                        mid-way are marked failed (see resume_unfinished_jobs).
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


INTERRUPTED_MESSAGE = (
    "Processing stopped because the server restarted, most likely because it ran out "
    "of memory. Click Retry. If it fails again, the file is too large for the free "
    "server: try a smaller file or split it into parts."
)


def resume_unfinished_jobs() -> int:
    """Inline mode, at startup: pick up jobs cut off by a restart.

    Documents that were only queued are processed again. Documents that were in the
    middle of processing are marked failed instead: if that file made the server run
    out of memory, re-processing it on every start would crash the server again and
    again (and keep the whole site asleep). The user can press Retry.
    """
    if not is_inline():
        return 0
    with sync_session() as db:
        documents = list(db.scalars(select(Document).where(Document.status.in_(UNFINISHED))))
        queued = [d.id for d in documents if d.status == DocumentStatus.QUEUED]
        for document in documents:
            if document.status != DocumentStatus.QUEUED:
                document.status = DocumentStatus.FAILED
                document.error_message = INTERRUPTED_MESSAGE
        db.commit()
    for document_id in queued:
        _executor.submit(_process, document_id)
    if documents:
        logger.info(
            "Startup: resumed %d queued documents, marked %d interrupted ones as failed",
            len(queued),
            len(documents) - len(queued),
        )
    return len(queued)
