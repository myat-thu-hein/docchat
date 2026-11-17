"""Demo mode.

The seed script processes the sample documents once into a *template* collection.
Each "Try demo" click creates a fresh demo user and copies that collection, its
files and its already-embedded chunks (a fast SQL copy, no re-processing). Every
visitor gets a private sandbox in about a second, and copies older than
DEMO_TTL_HOURS are deleted.
"""

import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Collection, Document, User

logger = logging.getLogger(__name__)

TEMPLATE_EMAIL = "demo-template@docchat.internal"
DEMO_COLLECTION_NAME = "Sample documents"
DEMO_COLLECTION_DESCRIPTION = "Two sample documents to try DocChat with. Upload your own anytime."


class DemoUnavailableError(AppError):
    status_code = 503
    code = "demo_unavailable"


class DemoService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_demo_user(self) -> User:
        template = await self.db.scalar(
            select(Collection).join(User).where(User.email == TEMPLATE_EMAIL)
        )
        documents = (
            list(
                await self.db.scalars(select(Document).where(Document.collection_id == template.id))
            )
            if template
            else []
        )
        if template is None or not documents:
            raise DemoUnavailableError(
                "The demo isn't set up yet. Run: python -m scripts.seed_demo"
            )

        user = User(
            email=f"demo-{secrets.token_hex(6)}@demo.docchat.internal",
            full_name="Demo user",
            is_demo=True,
        )
        collection = Collection(
            user=user, name=DEMO_COLLECTION_NAME, description=DEMO_COLLECTION_DESCRIPTION
        )
        self.db.add_all([user, collection])
        await self.db.flush()

        copies: list[tuple[str, str]] = []
        for source in documents:
            new_id = uuid.uuid4()
            key = f"users/{user.id}/documents/{new_id}{source.storage_key[source.storage_key.rfind('.') :]}"
            copies.append((source.storage_key, key))
            self.db.add(
                Document(
                    id=new_id,
                    collection_id=collection.id,
                    user_id=user.id,
                    filename=source.filename,
                    content_type=source.content_type,
                    size_bytes=source.size_bytes,
                    storage_key=key,
                    status=source.status,
                    page_count=source.page_count,
                    chunk_count=source.chunk_count,
                )
            )
            await self.db.flush()
            # Copy chunks (with their embeddings) in one INSERT ... SELECT.
            await self.db.execute(
                text(
                    """
                    INSERT INTO chunks (id, document_id, collection_id, page_number,
                                        chunk_index, content, token_count, embedding)
                    SELECT gen_random_uuid(), :new_doc, :new_collection, page_number,
                           chunk_index, content, token_count, embedding
                    FROM chunks WHERE document_id = :old_doc
                    """
                ),
                {"new_doc": new_id, "new_collection": collection.id, "old_doc": source.id},
            )

        for source_key, dest_key in copies:
            await run_in_threadpool(storage.copy_object, source_key, dest_key)
        await self.db.commit()
        _schedule_cleanup()
        return user


def _schedule_cleanup() -> None:
    from app.workers.background import submit_demo_cleanup

    submit_demo_cleanup()


def cleanup_expired_demo_users(db: Session) -> int:
    """Delete demo users older than the TTL, with their files. Returns how many."""
    cutoff = datetime.now(UTC) - timedelta(hours=get_settings().demo_ttl_hours)
    user_ids = list(
        db.scalars(select(User.id).where(User.is_demo.is_(True), User.created_at < cutoff))
    )
    if not user_ids:
        return 0
    keys = list(db.scalars(select(Document.storage_key).where(Document.user_id.in_(user_ids))))
    db.execute(delete(User).where(User.id.in_(user_ids)))  # everything else cascades
    db.commit()
    storage.delete_objects(keys)
    logger.info("Deleted %d expired demo users", len(user_ids))
    return len(user_ids)
