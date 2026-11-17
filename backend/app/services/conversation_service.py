import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.models import Conversation, Message, User
from app.repositories.conversations import ConversationRepository
from app.repositories.documents import DocumentRepository
from app.schemas.conversation import ConversationCreate, ConversationUpdate
from app.services.chat_service import DEFAULT_TITLE
from app.services.collection_service import CollectionService


class ConversationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = ConversationRepository(db)

    async def get_owned(self, conversation_id: uuid.UUID, user: User) -> Conversation:
        conversation = await self.repo.get_owned(conversation_id, user.id)
        if conversation is None:
            raise NotFoundError("Conversation not found.")
        return conversation

    async def _validate_documents(
        self, collection_id: uuid.UUID, document_ids: list[uuid.UUID] | None
    ) -> list[uuid.UUID] | None:
        if not document_ids:
            return None
        unique = list(dict.fromkeys(document_ids))
        found = await DocumentRepository(self.db).ids_in_collection(collection_id, unique)
        if len(found) != len(unique):
            raise AppError(
                "Some selected documents aren't in this collection.", code="invalid_documents"
            )
        return unique

    async def create(self, user: User, data: ConversationCreate) -> Conversation:
        collection = await CollectionService(self.db).get_owned(data.collection_id, user)
        conversation = await self.repo.add(
            Conversation(
                user_id=user.id,
                collection_id=collection.id,
                title=data.title or DEFAULT_TITLE,
                document_ids=await self._validate_documents(collection.id, data.document_ids),
            )
        )
        await self.db.commit()
        return conversation

    async def list_for_user(
        self, user: User, collection_id: uuid.UUID | None
    ) -> list[Conversation]:
        return await self.repo.list_for_user(user.id, collection_id)

    async def update(
        self, conversation_id: uuid.UUID, user: User, data: ConversationUpdate
    ) -> Conversation:
        conversation = await self.get_owned(conversation_id, user)
        if data.title is not None:
            conversation.title = data.title
        if "document_ids" in data.model_fields_set:
            conversation.document_ids = await self._validate_documents(
                conversation.collection_id, data.document_ids
            )
        await self.db.commit()
        await self.db.refresh(conversation)
        return conversation

    async def delete(self, conversation_id: uuid.UUID, user: User) -> None:
        await self.repo.delete(await self.get_owned(conversation_id, user))
        await self.db.commit()

    async def messages(self, conversation_id: uuid.UUID, user: User) -> list[Message]:
        conversation = await self.get_owned(conversation_id, user)
        return await self.repo.messages(conversation.id)
