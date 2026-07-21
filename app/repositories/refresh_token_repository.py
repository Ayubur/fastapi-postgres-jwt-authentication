import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_token_hash(self, token_hash: str) -> RefreshToken | None:
        return await self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))

    def create(self, user_id: uuid.UUID, token_hash: str, expires_at: datetime) -> None:
        self.db.add(RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at))

    def revoke(self, token: RefreshToken) -> None:
        token.revoked = True
