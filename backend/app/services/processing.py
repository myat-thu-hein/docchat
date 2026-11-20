"""The background pipeline: queued → parsing → embedding → ready (or failed).

Runs inside the Celery worker with a synchronous DB session. Safe to run twice for
the same document: old chunks are replaced, and finished documents are skipped.
"""

import gc
import logging
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import get_settings
from app.models import Chunk, Document, DocumentStatus
from app.services.embeddings import get_embedder
from app.services.ingestion import ExtractionError, chunk_pages, extract_pages

logger = logging.getLogger(__name__)
EMBED_BATCH = 32  # passages handed to the embedder per call (it sub-batches further)


def _set_status(db: Session, document: Document, status: DocumentStatus, **fields: object) -> None:
    document.status = status
    for name, value in fields.items():
        setattr(document, name, value)
    db.commit()


def process_document(db: Session, document_id: uuid.UUID) -> None:
    document = db.get(Document, document_id)
    if document is None:
        logger.info("Document %s was deleted before processing", document_id)
        return
    if document.status == DocumentStatus.READY:
        return

    settings = get_settings()
    try:
        _set_status(db, document, DocumentStatus.PARSING, error_message=None)
        pages = extract_pages(storage.download_bytes(document.storage_key), document.content_type)
        drafts = chunk_pages(pages, settings.chunk_size_tokens, settings.chunk_overlap_tokens)
        if not drafts:
            raise ExtractionError(
                "No text found. If this is a scanned PDF, it needs OCR before uploading."
            )
        _set_status(db, document, DocumentStatus.EMBEDDING, page_count=len(pages))

        embedder = get_embedder()
        vectors: list[list[float]] = []
        for start in range(0, len(drafts), EMBED_BATCH):
            batch = drafts[start : start + EMBED_BATCH]
            vectors.extend(embedder.embed_documents([d.content for d in batch]))

        # Chunks and the READY status are committed together: retrieval never sees
        # half-processed documents.
        db.execute(delete(Chunk).where(Chunk.document_id == document.id))
        db.add_all(
            Chunk(
                document_id=document.id,
                collection_id=document.collection_id,
                page_number=draft.page_number,
                chunk_index=draft.chunk_index,
                content=draft.content,
                token_count=draft.token_count,
                embedding=vector,
            )
            for draft, vector in zip(drafts, vectors, strict=True)
        )
        _set_status(db, document, DocumentStatus.READY, chunk_count=len(drafts))
        logger.info("Processed %s: %d pages, %d chunks", document.id, len(pages), len(drafts))
        del vectors, drafts, pages
        gc.collect()  # hand the parsing/embedding memory back before the next job
    except Exception as exc:
        db.rollback()
        message = (
            str(exc)
            if isinstance(exc, ExtractionError)
            else "Processing failed unexpectedly. Please try uploading the file again."
        )
        if not isinstance(exc, ExtractionError):
            logger.exception("Processing failed for document %s", document_id)
        document = db.get(Document, document_id)
        if document is not None:  # it may have been deleted meanwhile
            _set_status(db, document, DocumentStatus.FAILED, error_message=message)
