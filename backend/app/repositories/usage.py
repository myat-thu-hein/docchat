import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UsageAction, UsageLog


class UsageRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def count_since(self, user_id: uuid.UUID, action: UsageAction, since: datetime) -> int:
        count = await self.db.scalar(
            select(func.count(UsageLog.id)).where(
                UsageLog.user_id == user_id,
                UsageLog.action == action,
                UsageLog.created_at >= since,
            )
        )
        return int(count or 0)

    async def log(self, user_id: uuid.UUID, action: UsageAction) -> None:
        self.db.add(UsageLog(user_id=user_id, action=action))
        await self.db.flush()

    async def delete_latest(self, user_id: uuid.UUID, action: UsageAction) -> None:
        latest = (
            select(UsageLog.id)
            .where(UsageLog.user_id == user_id, UsageLog.action == action)
            .order_by(UsageLog.created_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        await self.db.execute(delete(UsageLog).where(UsageLog.id == latest))
