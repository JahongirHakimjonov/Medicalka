import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Depends
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.settings import get_settings
from db.dependencies import get_db_session
from db.models.verification import EmailVerificationToken


class VerificationCRUD:
    def __init__(self, session: AsyncSession = Depends(get_db_session)):
        self.session = session

    async def create_for_user(self, user_id: uuid.UUID) -> EmailVerificationToken:
        settings = get_settings()
        await self.session.execute(
            delete(EmailVerificationToken).where(EmailVerificationToken.user_id == user_id),
        )
        token = EmailVerificationToken(
            user_id=user_id,
            token=secrets.token_urlsafe(32),
            expires_at=datetime.now(UTC) + timedelta(hours=settings.verification_token_expire_hours),
        )
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_by_token(self, token: str) -> EmailVerificationToken | None:
        result = await self.session.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.token == token),
        )
        return result.scalar_one_or_none()

    async def delete(self, verification: EmailVerificationToken) -> None:
        await self.session.delete(verification)
        await self.session.flush()
