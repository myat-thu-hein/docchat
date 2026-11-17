import uuid

from fastapi import APIRouter, File, Request, UploadFile, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.schemas.collection import CollectionCreate, CollectionOut, CollectionUpdate
from app.schemas.document import DocumentOut
from app.services.collection_service import CollectionService
from app.services.document_service import DocumentService, FileTooLargeError

router = APIRouter(prefix="/collections", tags=["collections"])


@router.get("", response_model=list[CollectionOut], summary="Your collections")
async def list_collections(user: CurrentUser, db: DbSession) -> list[CollectionOut]:
    return await CollectionService(db).list_for_user(user)


@router.post(
    "",
    response_model=CollectionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a collection",
)
async def create_collection(
    data: CollectionCreate, user: CurrentUser, db: DbSession
) -> CollectionOut:
    return await CollectionService(db).create(user, data)


@router.get("/{collection_id}", response_model=CollectionOut, summary="One collection")
async def get_collection(
    collection_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> CollectionOut:
    return await CollectionService(db).get(collection_id, user)


@router.patch(
    "/{collection_id}", response_model=CollectionOut, summary="Rename / edit a collection"
)
async def update_collection(
    collection_id: uuid.UUID, data: CollectionUpdate, user: CurrentUser, db: DbSession
) -> CollectionOut:
    return await CollectionService(db).update(collection_id, user, data)


@router.delete(
    "/{collection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a collection with all its documents and chats",
)
async def delete_collection(collection_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    await CollectionService(db).delete(collection_id, user)


@router.get(
    "/{collection_id}/documents",
    response_model=list[DocumentOut],
    summary="Documents in a collection (with processing status)",
)
async def list_documents(
    collection_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> list[DocumentOut]:
    documents = await DocumentService(db).list_for_collection(collection_id, user)
    return [DocumentOut.model_validate(d) for d in documents]


@router.post(
    "/{collection_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a document (PDF, DOCX, TXT, MD; max 20 MB). Processing runs in the background.",
)
async def upload_document(
    collection_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
) -> DocumentOut:
    settings = get_settings()
    # Cheap early check; the exact size is verified again after the upload.
    declared = int(request.headers.get("content-length") or 0)
    if declared > settings.max_upload_bytes + 1_048_576:
        raise FileTooLargeError(f"Files can be at most {settings.max_upload_mb} MB.")
    document = await DocumentService(db).upload(collection_id, user, file)
    return DocumentOut.model_validate(document)
