import uuid

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Collection, Document, DocumentStatus


class CollectionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_owned(self, collection_id: uuid.UUID, user_id: uuid.UUID) -> Collection | None:
        result: Collection | None = await self.db.scalar(
            select(Collection).where(Collection.id == collection_id, Collection.user_id == user_id)
        )
        return result

    async def get_by_name(self, user_id: uuid.UUID, name: str) -> Collection | None:
        result: Collection | None = await self.db.scalar(
            select(Collection).where(
                Collection.user_id == user_id, func.lower(Collection.name) == name.lower()
            )
        )
        return result

    async def list_with_counts(self, user_id: uuid.UUID) -> list[tuple[Collection, int, int]]:
        """Collections, newest first, with (document count, ready document count)."""
        ready = func.count(case((Document.status == DocumentStatus.READY, 1)))
        rows = await self.db.execute(
            select(Collection, func.count(Document.id), ready)
            .outerjoin(Document, Document.collection_id == Collection.id)
            .where(Collection.user_id == user_id)
            .group_by(Collection.id)
            .order_by(Collection.updated_at.desc())
        )
        return [(c, int(total), int(ready_count)) for c, total, ready_count in rows.all()]

    async def counts(self, collection_id: uuid.UUID) -> tuple[int, int]:
        ready = func.count(case((Document.status == DocumentStatus.READY, 1)))
        row = (
            await self.db.execute(
                select(func.count(Document.id), ready).where(
                    Document.collection_id == collection_id
                )
            )
        ).one()
        return int(row[0]), int(row[1])

    async def add(self, collection: Collection) -> Collection:
        self.db.add(collection)
        await self.db.flush()
        await self.db.refresh(collection)
        return collection

    async def delete(self, collection: Collection) -> None:
        await self.db.delete(collection)
