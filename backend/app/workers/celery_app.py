"""Celery app for background document processing.

Start a worker with:  celery -A app.workers.celery_app worker --loglevel=info
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "docchat",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    # A task is acknowledged only after it finishes, so a crashed worker's job is retried.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Embedding is CPU-heavy; take one job at a time per worker process.
    worker_prefetch_multiplier=1,
    result_expires=3600,
    # In tests, tasks run inline (no worker needed) so the whole pipeline is exercised.
    task_always_eager=settings.environment == "test",
    task_eager_propagates=True,
)
