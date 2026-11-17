import logging
import uuid
from pathlib import PurePath
from typing import BinaryIO

from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import storage
from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models import Chunk, Document, DocumentStatus, UsageAction, User
from app.repositories.documents import DocumentRepository
from app.services.collection_service import CollectionService
from app.services.ingestion import ExtractionError, detect_content_type, page_text
from app.services.usage_service import UsageService

logger = logging.getLogger(__name__)
MAX_DOCUMENTS_PER_COLLECTION = 100


class FileTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"


def _safe_filename(name: str | None) -> str:
    base = PurePath((name or "document").replace("\\", "/")).name.strip() or "document"
    return base[:255]


def _file_size(fileobj: BinaryIO) -> int:
    fileobj.seek(0, 2)
    size = fileobj.tell()
    fileobj.seek(0)
    return size


def enqueue_processing(document_id: uuid.UUID) -> None:
    from app.workers.background import submit_processing

    submit_processing(document_id)


class DocumentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = DocumentRepository(db)

    async def get_owned(self, document_id: uuid.UUID, user: User) -> Document:
        document = await self.repo.get_owned(document_id, user.id)
        if document is None:
            raise NotFoundError("Document not found.")
        return document

    async def list_for_collection(self, collection_id: uuid.UUID, user: User) -> list[Document]:
        await CollectionService(self.db).get_owned(collection_id, user)
        return await self.repo.list_for_collection(collection_id)

    async def upload(self, collection_id: uuid.UUID, user: User, file: UploadFile) -> Document:
        settings = get_settings()
        collection = await CollectionService(self.db).get_owned(collection_id, user)
        usage = UsageService(self.db)
        await usage.ensure_allowed(user, UsageAction.UPLOAD)
        if len(await self.repo.list_for_collection(collection.id)) >= MAX_DOCUMENTS_PER_COLLECTION:
            raise AppError(
                f"A collection can hold at most {MAX_DOCUMENTS_PER_COLLECTION} documents."
            )

        filename = _safe_filename(file.filename)
        size = _file_size(file.file)
        if size == 0:
            raise AppError(f"{filename} is empty.", code="empty_file")
        if size > settings.max_upload_bytes:
            raise FileTooLargeError(
                f"{filename} is {size / 1_048_576:.1f} MB. The limit is {settings.max_upload_mb} MB."
            )
        content_type = detect_content_type(filename, file.file.read(8))
        file.file.seek(0)

        document_id = uuid.uuid4()
        key = f"users/{user.id}/documents/{document_id}{PurePath(filename).suffix.lower()}"
        await run_in_threadpool(storage.upload_file, key, file.file, content_type)

        document = await self.repo.add(
            Document(
                id=document_id,
                collection_id=collection.id,
                user_id=user.id,
                filename=filename,
                content_type=content_type,
                size_bytes=size,
                storage_key=key,
            )
        )
        await usage.record(user, UsageAction.UPLOAD)
        await self.db.commit()
        enqueue_processing(document.id)
        await self.db.refresh(document)
        return document

    async def retry(self, document_id: uuid.UUID, user: User) -> Document:
        """Queue a failed document for processing again (e.g. after a temporary error)."""
        document = await self.get_owned(document_id, user)
        if document.status != DocumentStatus.FAILED:
            raise AppError("Only documents that failed can be retried.", code="not_failed")
        document.status = DocumentStatus.QUEUED
        document.error_message = None
        await self.db.commit()
        enqueue_processing(document.id)
        await self.db.refresh(document)
        return document

    async def delete(self, document_id: uuid.UUID, user: User) -> None:
        document = await self.get_owned(document_id, user)
        key = document.storage_key
        await self.repo.delete(document)
        await self.db.commit()
        await run_in_threadpool(storage.delete_objects, [key])

    async def page_text(self, document_id: uuid.UUID, user: User, page: int) -> tuple[str, int]:
        document = await self.get_owned(document_id, user)
        data = await run_in_threadpool(storage.download_bytes, document.storage_key)
        try:
            return await run_in_threadpool(page_text, data, document.content_type, page)
        except IndexError:
            raise NotFoundError(f"Page {page} doesn't exist.") from None
        except ExtractionError as exc:
            raise AppError(str(exc)) from exc

    async def get_chunk(self, document_id: uuid.UUID, chunk_id: uuid.UUID, user: User) -> Chunk:
        await self.get_owned(document_id, user)
        chunk = await self.repo.get_chunk(document_id, chunk_id)
        if chunk is None:
            raise NotFoundError("Passage not found.")
        return chunk
