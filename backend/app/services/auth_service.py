from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import decode_token, hash_password, verify_password
from app.models import User
from app.repositories.users import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, UserOut


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        avatar_url=user.avatar_url,
        is_demo=user.is_demo,
        has_password=user.hashed_password is not None,
        google_linked=user.google_sub is not None,
    )


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)

    async def register(self, data: RegisterRequest) -> User:
        if await self.users.get_by_email(data.email):
            raise ConflictError(
                "An account with this email already exists. Try signing in instead.",
                code="email_taken",
            )
        user = await self.users.add(
            User(
                email=data.email,
                hashed_password=hash_password(data.password),
                full_name=data.full_name,
            )
        )
        await self.db.commit()
        return user

    async def login(self, data: LoginRequest) -> User:
        user = await self.users.get_by_email(data.email)
        if not verify_password(data.password, user.hashed_password if user else None):
            if user is not None and user.hashed_password is None and user.google_sub:
                raise UnauthorizedError(
                    "This account uses Google sign-in. Use 'Continue with Google'.",
                    code="use_google",
                )
            raise UnauthorizedError("Incorrect email or password.", code="invalid_credentials")
        assert user is not None
        return user

    async def user_from_refresh_token(self, token: str | None) -> User:
        payload = decode_token(token, "refresh") if token else None
        user = await self.users.get(payload.user_id) if payload else None
        if payload is None or user is None or user.token_version != payload.version:
            raise UnauthorizedError(
                "Your session has ended. Please sign in again.", code="not_authenticated"
            )
        return user

    async def logout(self, refresh_token: str | None) -> None:
        """Invalidate every token for this user (all devices), if the token is valid."""
        try:
            user = await self.user_from_refresh_token(refresh_token)
        except UnauthorizedError:
            return
        user.token_version += 1
        await self.db.commit()

    async def update_profile(self, user: User, full_name: str) -> User:
        user.full_name = full_name.strip()
        await self.db.commit()
        return user

    async def upsert_google_user(
        self, *, sub: str, email: str, name: str | None, picture: str | None
    ) -> User:
        """Find the user by Google id, else link by (verified) email, else create one."""
        user = await self.users.get_by_google_sub(sub)
        if user is None:
            user = await self.users.get_by_email(email)
            if user is not None:
                user.google_sub = sub
            else:
                user = await self.users.add(
                    User(email=email.lower(), google_sub=sub, full_name=name, avatar_url=picture)
                )
        user.full_name = user.full_name or name
        user.avatar_url = picture or user.avatar_url
        await self.db.commit()
        return user
