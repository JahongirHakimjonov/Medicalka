import uuid
from datetime import datetime

from fastapi import Depends
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.exceptions import ConflictError
from db.dependencies import get_db_session
from db.models.post import Post
from db.models.user import User


# Shared by the admin endpoint and the Celery cleanup task.
async def delete_expired_unverified_users(session: AsyncSession, cutoff: datetime) -> int:
    result = await session.execute(
        delete(User).where(User.is_verified.is_(False), User.created_at < cutoff).returning(User.id),
    )
    return len(result.scalars().all())


class UserCRUD:
    def __init__(self, session: AsyncSession = Depends(get_db_session)):
        self.session = session

    async def create(self, *, email: str, username: str, full_name: str, password_hash: str) -> User:
        user = User(
            email=email,
            username=username,
            full_name=full_name,
            password_hash=password_hash,
            is_verified=False,
        )
        self.session.add(user)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ConflictError(detail="User with this email or username already exists.") from exc
        return user

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        result = await self.session.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    async def update_profile(
        self,
        user: User,
        *,
        username: str | None = None,
        full_name: str | None = None,
    ) -> User:
        if username is not None:
            user.username = username
        if full_name is not None:
            user.full_name = full_name
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ConflictError(detail="Username is already taken.") from exc
        # updated_at is set by the database on UPDATE; reload it eagerly.
        await self.session.refresh(user, attribute_names=["updated_at"])
        return user

    async def mark_verified(self, user: User) -> User:
        user.is_verified = True
        await self.session.flush()
        return user

    async def get_feed_page(self, *, page: int, page_size: int) -> tuple[list[User], int]:
        offset = (page - 1) * page_size
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.posts).selectinload(Post.likes))
            .order_by(User.created_at, User.id)
            .offset(offset)
            .limit(page_size),
        )
        users = list(result.scalars().all())

        count_result = await self.session.execute(select(func.count()).select_from(User))
        total = count_result.scalar_one()
        return users, total

    async def delete_expired_unverified(self, cutoff: datetime) -> int:
        return await delete_expired_unverified_users(self.session, cutoff)
