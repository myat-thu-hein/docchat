import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Query, status
from fastapi.concurrency import iterate_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession
from app.core import storage
from app.schemas.conversation import Citation
from app.schemas.document import DocumentOut, PageTextOut
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/{document_id}", response_model=DocumentOut, summary="Document details and status")
async def get_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentOut:
    return DocumentOut.model_validate(await DocumentService(db).get_owned(document_id, user))


@router.post(
    "/{document_id}/retry",
    response_model=DocumentOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Process a failed document again",
)
async def retry_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentOut:
    return DocumentOut.model_validate(await DocumentService(db).retry(document_id, user))


@router.delete(
    "/{document_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a document"
)
async def delete_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    await DocumentService(db).delete(document_id, user)


@router.get(
    "/{document_id}/file",
    summary="The original file (streamed through the API, so it stays private)",
    response_class=StreamingResponse,
)
async def download_file(
    document_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> StreamingResponse:
    document = await DocumentService(db).get_owned(document_id, user)
    return StreamingResponse(
        iterate_in_threadpool(storage.stream_object(document.storage_key)),
        media_type=document.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(document.filename)}",
            "Content-Length": str(document.size_bytes),
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.get(
    "/{document_id}/pages",
    response_model=PageTextOut,
    summary="Text of one page (viewer for DOCX/TXT/MD files)",
)
async def get_page_text(
    document_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> PageTextOut:
    text, page_count = await DocumentService(db).page_text(document_id, user, page)
    return PageTextOut(page_number=page, page_count=page_count, text=text)


@router.get(
    "/{document_id}/chunks/{chunk_id}",
    response_model=Citation,
    summary="One passage (used to open a citation)",
)
async def get_chunk(
    document_id: uuid.UUID, chunk_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> Citation:
    service = DocumentService(db)
    chunk = await service.get_chunk(document_id, chunk_id, user)
    document = await service.get_owned(document_id, user)
    return Citation(
        index=0,
        chunk_id=chunk.id,
        document_id=document.id,
        filename=document.filename,
        page_number=chunk.page_number,
        content=chunk.content,
    )
