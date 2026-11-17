import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document


class DocumentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_owned(self, document_id: uuid.UUID, user_id: uuid.UUID) -> Document | None:
        result: Document | None = await self.db.scalar(
            select(Document).where(Document.id == document_id, Document.user_id == user_id)
        )
        return result

    async def list_for_collection(self, collection_id: uuid.UUID) -> list[Document]:
        rows = await self.db.scalars(
            select(Document)
            .where(Document.collection_id == collection_id)
            .order_by(Document.created_at.desc())
        )
        return list(rows)

    async def storage_keys_for_collection(self, collection_id: uuid.UUID) -> list[str]:
        rows = await self.db.scalars(
            select(Document.storage_key).where(Document.collection_id == collection_id)
        )
        return list(rows)

    async def ids_in_collection(
        self, collection_id: uuid.UUID, document_ids: list[uuid.UUID]
    ) -> set[uuid.UUID]:
        rows = await self.db.scalars(
            select(Document.id).where(
                Document.collection_id == collection_id, Document.id.in_(document_ids)
            )
        )
        return set(rows)

    async def add(self, document: Document) -> Document:
        self.db.add(document)
        await self.db.flush()
        await self.db.refresh(document)
        return document

    async def delete(self, document: Document) -> None:
        await self.db.delete(document)

    async def get_chunk(self, document_id: uuid.UUID, chunk_id: uuid.UUID) -> Chunk | None:
        result: Chunk | None = await self.db.scalar(
            select(Chunk).where(Chunk.id == chunk_id, Chunk.document_id == document_id)
        )
        return result
