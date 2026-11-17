import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin
from app.models.enums import UsageAction, str_enum


class UsageLog(UUIDPrimaryKeyMixin, Base):
    """One row per metered action; daily limits are a COUNT over today's rows."""

    __tablename__ = "usage_logs"
    __table_args__ = (
        Index("ix_usage_logs_user_action_created", "user_id", "action", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    action: Mapped[UsageAction] = mapped_column(str_enum(UsageAction, "usage_action"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
