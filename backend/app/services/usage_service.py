"""Per-user daily limits on questions and uploads (reset at midnight UTC)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import LimitExceededError
from app.models import UsageAction, User
from app.repositories.usage import UsageRepository
from app.schemas.conversation import UsageOut


def start_of_today() -> datetime:
    return datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def limit_for(user: User, action: UsageAction) -> int:
    s = get_settings()
    if action == UsageAction.QUESTION:
        return s.demo_daily_question_limit if user.is_demo else s.daily_question_limit
    return s.demo_daily_upload_limit if user.is_demo else s.daily_upload_limit


class UsageService:
    def __init__(self, db: AsyncSession) -> None:
        self.repo = UsageRepository(db)

    async def ensure_allowed(self, user: User, action: UsageAction, amount: int = 1) -> None:
        used = await self.repo.count_since(user.id, action, start_of_today())
        limit = limit_for(user, action)
        if used + amount > limit:
            noun = "questions" if action == UsageAction.QUESTION else "uploads"
            raise LimitExceededError(
                f"You've reached your daily limit of {limit} {noun}. It resets at midnight UTC.",
                details={"limit": limit, "used": used},
            )

    async def record(self, user: User, action: UsageAction) -> None:
        await self.repo.log(user.id, action)

    async def summary(self, user: User) -> UsageOut:
        today = start_of_today()
        return UsageOut(
            questions_today=await self.repo.count_since(user.id, UsageAction.QUESTION, today),
            question_limit=limit_for(user, UsageAction.QUESTION),
            uploads_today=await self.repo.count_since(user.id, UsageAction.UPLOAD, today),
            upload_limit=limit_for(user, UsageAction.UPLOAD),
            resets_at=today + timedelta(days=1),
        )
