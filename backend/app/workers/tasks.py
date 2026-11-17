import uuid

from app.db.session import sync_session
from app.services.processing import process_document
from app.workers.celery_app import celery_app


@celery_app.task(name="docchat.ping")
def ping() -> str:
    """Smoke-test task: proves the API → Redis → worker round trip works."""
    return "pong"


@celery_app.task(name="docchat.process_document")
def process_document_task(document_id: str) -> None:
    with sync_session() as db:
        process_document(db, uuid.UUID(document_id))


@celery_app.task(name="docchat.cleanup_demo_users")
def cleanup_demo_users_task() -> int:
    from app.services.demo_service import cleanup_expired_demo_users

    with sync_session() as db:
        return cleanup_expired_demo_users(db)
