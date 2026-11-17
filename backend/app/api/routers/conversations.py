import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.schemas.conversation import (
    AskRequest,
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
)
from app.services.chat_service import ChatService, stream_answer
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["conversations"])
ask_limit = Depends(rate_limit("ask", lambda: get_settings().ask_rate_limit_per_minute))


@router.post(
    "",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Start a conversation",
)
async def create_conversation(
    data: ConversationCreate, user: CurrentUser, db: DbSession
) -> ConversationOut:
    return ConversationOut.model_validate(await ConversationService(db).create(user, data))


@router.get("", response_model=list[ConversationOut], summary="Your conversations, newest first")
async def list_conversations(
    user: CurrentUser,
    db: DbSession,
    collection_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[ConversationOut]:
    conversations = await ConversationService(db).list_for_user(user, collection_id)
    return [ConversationOut.model_validate(c) for c in conversations]


@router.get("/{conversation_id}", response_model=ConversationOut, summary="One conversation")
async def get_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> ConversationOut:
    return ConversationOut.model_validate(
        await ConversationService(db).get_owned(conversation_id, user)
    )


@router.patch(
    "/{conversation_id}", response_model=ConversationOut, summary="Rename or change document scope"
)
async def update_conversation(
    conversation_id: uuid.UUID, data: ConversationUpdate, user: CurrentUser, db: DbSession
) -> ConversationOut:
    return ConversationOut.model_validate(
        await ConversationService(db).update(conversation_id, user, data)
    )


@router.delete(
    "/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a conversation"
)
async def delete_conversation(conversation_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    await ConversationService(db).delete(conversation_id, user)


@router.get(
    "/{conversation_id}/messages", response_model=list[MessageOut], summary="Messages, oldest first"
)
async def list_messages(
    conversation_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[MessageOut]:
    messages = await ConversationService(db).messages(conversation_id, user)
    return [MessageOut.model_validate(m) for m in messages]


@router.post(
    "/{conversation_id}/ask",
    dependencies=[ask_limit],
    response_class=StreamingResponse,
    summary="Ask a question; the answer streams back as Server-Sent Events",
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def ask(
    conversation_id: uuid.UUID, data: AskRequest, user: CurrentUser, db: DbSession
) -> StreamingResponse:
    conversation, question, history, llm = await ChatService(db).prepare(
        conversation_id, user, data.question
    )
    return StreamingResponse(
        stream_answer(conversation, data.question, history, llm, question.id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",  # tell proxies (nginx etc.) not to buffer the stream
        },
    )
