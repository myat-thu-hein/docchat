import uuid

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import storage
from app.core.errors import ConflictError, NotFoundError
from app.models import Collection, User
from app.repositories.collections import CollectionRepository
from app.repositories.documents import DocumentRepository
from app.schemas.collection import CollectionCreate, CollectionOut, CollectionUpdate

MAX_COLLECTIONS = 50


def to_out(collection: Collection, total: int = 0, ready: int = 0) -> CollectionOut:
    out = CollectionOut.model_validate(collection)
    out.document_count, out.ready_count = total, ready
    return out


class CollectionService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = CollectionRepository(db)

    async def get_owned(self, collection_id: uuid.UUID, user: User) -> Collection:
        collection = await self.repo.get_owned(collection_id, user.id)
        if collection is None:
            raise NotFoundError("Collection not found.")
        return collection

    async def list_for_user(self, user: User) -> list[CollectionOut]:
        return [
            to_out(c, total, ready) for c, total, ready in await self.repo.list_with_counts(user.id)
        ]

    async def get(self, collection_id: uuid.UUID, user: User) -> CollectionOut:
        collection = await self.get_owned(collection_id, user)
        return to_out(collection, *await self.repo.counts(collection.id))

    async def create(self, user: User, data: CollectionCreate) -> CollectionOut:
        if len(await self.repo.list_with_counts(user.id)) >= MAX_COLLECTIONS:
            raise ConflictError(f"You can have at most {MAX_COLLECTIONS} collections.")
        await self._ensure_unique_name(user, data.name)
        collection = await self.repo.add(
            Collection(user_id=user.id, name=data.name, description=data.description)
        )
        await self.db.commit()
        return to_out(collection)

    async def update(
        self, collection_id: uuid.UUID, user: User, data: CollectionUpdate
    ) -> CollectionOut:
        collection = await self.get_owned(collection_id, user)
        if data.name is not None and data.name.lower() != collection.name.lower():
            await self._ensure_unique_name(user, data.name)
            collection.name = data.name
        elif data.name is not None:
            collection.name = data.name
        if "description" in data.model_fields_set:
            collection.description = data.description or None
        await self.db.commit()
        await self.db.refresh(collection)
        return to_out(collection, *await self.repo.counts(collection.id))

    async def delete(self, collection_id: uuid.UUID, user: User) -> None:
        collection = await self.get_owned(collection_id, user)
        keys = await DocumentRepository(self.db).storage_keys_for_collection(collection.id)
        await self.repo.delete(collection)  # documents, chunks, conversations cascade
        await self.db.commit()
        await run_in_threadpool(storage.delete_objects, keys)

    async def _ensure_unique_name(self, user: User, name: str) -> None:
        if await self.repo.get_by_name(user.id, name):
            raise ConflictError(f'You already have a collection named "{name}".')
