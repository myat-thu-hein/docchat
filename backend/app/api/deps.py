from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnauthorizedError
from app.core.security import ACCESS_COOKIE, decode_token
from app.db.session import get_db
from app.models import User
from app.repositories.users import UserRepository

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(request: Request, db: DbSession) -> User:
    token = request.cookies.get(ACCESS_COOKIE)
    payload = decode_token(token, "access") if token else None
    if payload is None:
        raise UnauthorizedError("Please sign in to continue.", code="not_authenticated")
    user = await UserRepository(db).get(payload.user_id)
    if user is None or user.token_version != payload.version:
        raise UnauthorizedError(
            "Your session has ended. Please sign in again.", code="not_authenticated"
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
