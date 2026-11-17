from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.conversation import UsageOut
from app.services.usage_service import UsageService

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("", response_model=UsageOut, summary="Today's questions and uploads vs. your limits")
async def get_usage(user: CurrentUser, db: DbSession) -> UsageOut:
    return await UsageService(db).summary(user)
