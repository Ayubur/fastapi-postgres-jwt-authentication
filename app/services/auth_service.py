import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import messages
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.user import User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)

    async def register(self, email: str, password: str) -> User:
        if await self.users.get_by_email(email) is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail=messages.EMAIL_ALREADY_REGISTERED)

        user = await self.users.create(email, hash_password(password))
        await self.db.commit()
        return user

    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self.users.get_by_email(email)
        if user is None or not user.is_active or not verify_password(password, user.hashed_password):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=messages.INVALID_EMAIL_OR_PASSWORD)

        access_token = create_access_token(user.id)
        refresh_token = self._issue_refresh_token(user.id)
        await self.db.commit()

        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    async def refresh_token(self, raw_token: str) -> TokenResponse:
        stored = await self.refresh_tokens.get_by_token_hash(hash_refresh_token(raw_token))

        now = datetime.now(timezone.utc)
        if stored is None or stored.revoked or stored.expires_at < now:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=messages.INVALID_OR_EXPIRED_REFRESH_TOKEN)

        user = await self.users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=messages.INVALID_OR_EXPIRED_REFRESH_TOKEN)

        self.refresh_tokens.revoke(stored)
        access_token = create_access_token(user.id)
        new_refresh_token = self._issue_refresh_token(user.id)
        await self.db.commit()

        return TokenResponse(access_token=access_token, refresh_token=new_refresh_token)

    def _issue_refresh_token(self, user_id: uuid.UUID) -> str:
        raw_token = generate_refresh_token()
        expires_at = datetime.now(timezone.utc) + timedelta(days=get_settings().refresh_token_expire_days)
        self.refresh_tokens.create(user_id, hash_refresh_token(raw_token), expires_at)
        return raw_token
