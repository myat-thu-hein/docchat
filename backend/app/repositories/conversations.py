import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation, Message, MessageRole


class ConversationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_owned(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> Conversation | None:
        result: Conversation | None = await self.db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )
        return result

    async def list_for_user(
        self, user_id: uuid.UUID, collection_id: uuid.UUID | None
    ) -> list[Conversation]:
        query = select(Conversation).where(Conversation.user_id == user_id)
        if collection_id is not None:
            query = query.where(Conversation.collection_id == collection_id)
        rows = await self.db.scalars(query.order_by(Conversation.updated_at.desc()))
        return list(rows)

    async def add(self, conversation: Conversation) -> Conversation:
        self.db.add(conversation)
        await self.db.flush()
        await self.db.refresh(conversation)
        return conversation

    async def delete(self, conversation: Conversation) -> None:
        await self.db.delete(conversation)

    async def touch(self, conversation_id: uuid.UUID) -> None:
        await self.db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(updated_at=func.now())
        )

    async def messages(self, conversation_id: uuid.UUID) -> list[Message]:
        rows = await self.db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at, Message.id)
        )
        return list(rows)

    async def recent_messages(self, conversation_id: uuid.UUID, limit: int) -> list[Message]:
        """The last `limit` messages, oldest first."""
        rows = await self.db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        return list(reversed(list(rows)))

    async def add_message(self, message: Message) -> Message:
        self.db.add(message)
        await self.db.flush()
        await self.db.refresh(message)
        return message

    async def count_user_messages(self, conversation_id: uuid.UUID) -> int:
        count = await self.db.scalar(
            select(func.count(Message.id)).where(
                Message.conversation_id == conversation_id, Message.role == MessageRole.USER
            )
        )
        return int(count or 0)
