"""Seed demo mode: process the sample PDFs once into the demo *template* collection.

Run once per environment (docker compose's bootstrap step does it automatically):
    python -m scripts.seed_demo

Idempotent: if the template is already processed it does nothing. Use --force to
rebuild it (e.g. after changing the embedding model).
"""

import argparse
import io
import logging
import uuid
from pathlib import Path

from sqlalchemy import delete, select

from app.core import storage
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import sync_session
from app.models import Collection, Document, DocumentStatus, User
from app.services.demo_service import (
    DEMO_COLLECTION_DESCRIPTION,
    DEMO_COLLECTION_NAME,
    TEMPLATE_EMAIL,
)
from app.services.ingestion import PDF
from app.services.processing import process_document

logger = logging.getLogger("seed_demo")
SEED_DIR = Path(__file__).resolve().parent.parent / "seed_data"
SAMPLES = [
    ("Northwind Employee Handbook.pdf", "northwind-employee-handbook.pdf"),
    ("Honeybee Field Guide.pdf", "honeybee-field-guide.pdf"),
]


def seed(force: bool = False) -> None:
    with sync_session() as db:
        template = db.scalar(select(User).where(User.email == TEMPLATE_EMAIL))
        if template and force:
            keys = list(
                db.scalars(select(Document.storage_key).where(Document.user_id == template.id))
            )
            db.execute(delete(User).where(User.id == template.id))
            db.commit()
            storage.delete_objects(keys)
            template = None

        if template is not None:
            statuses = list(
                db.scalars(select(Document.status).where(Document.user_id == template.id))
            )
            if len(statuses) == len(SAMPLES) and all(s == DocumentStatus.READY for s in statuses):
                logger.info("Demo template already seeded; nothing to do")
                return
            db.execute(delete(User).where(User.id == template.id))  # half-seeded: start over
            db.commit()

        user = User(email=TEMPLATE_EMAIL, full_name="Demo template")
        collection = Collection(
            user=user, name=DEMO_COLLECTION_NAME, description=DEMO_COLLECTION_DESCRIPTION
        )
        db.add_all([user, collection])
        db.flush()

        document_ids = []
        for display_name, file_name in SAMPLES:
            data = (SEED_DIR / file_name).read_bytes()
            document_id = uuid.uuid4()
            key = f"demo-template/{document_id}.pdf"
            storage.upload_file(key, io.BytesIO(data), PDF)
            db.add(
                Document(
                    id=document_id,
                    collection_id=collection.id,
                    user_id=user.id,
                    filename=display_name,
                    content_type=PDF,
                    size_bytes=len(data),
                    storage_key=key,
                )
            )
            document_ids.append(document_id)
        db.commit()

        for document_id in document_ids:
            process_document(db, document_id)
            status = db.get(Document, document_id)
            if status is None or status.status != DocumentStatus.READY:
                raise RuntimeError(f"Seeding failed: {status.error_message if status else '?'}")
        logger.info("Seeded demo template with %d documents", len(document_ids))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="rebuild the template from scratch")
    args = parser.parse_args()
    configure_logging(get_settings().log_level)
    seed(force=args.force)
