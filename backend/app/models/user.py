from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Integer, String, false, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.collection import Collection


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    # Null for accounts that only ever signed in with Google.
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str | None] = mapped_column(String(120))
    avatar_url: Mapped[str | None] = mapped_column(String(1024))
    # Google's stable account id ("sub" claim), set when the user links Google.
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, server_default=false(), default=False)
    # Bumped on logout: every JWT carries it, so old tokens stop working everywhere.
    token_version: Mapped[int] = mapped_column(Integer, server_default=text("0"), default=0)

    collections: Mapped[list["Collection"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
