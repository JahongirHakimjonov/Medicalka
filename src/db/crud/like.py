import uuid

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from db.dependencies import get_db_session
from db.models.like import Like


class LikeCRUD:
    def __init__(self, session: AsyncSession = Depends(get_db_session)):
        self.session = session

    async def get(self, *, user_id: uuid.UUID, post_id: uuid.UUID) -> Like | None:
        return await self.session.get(Like, (user_id, post_id))

    async def add(self, *, user_id: uuid.UUID, post_id: uuid.UUID) -> bool:
        if await self.get(user_id=user_id, post_id=post_id) is not None:
            return False
        self.session.add(Like(user_id=user_id, post_id=post_id))
        try:
            await self.session.flush()
        except IntegrityError:
            # The composite primary key catches a concurrent duplicate insert.
            await self.session.rollback()
            return False
        return True

    async def remove(self, *, user_id: uuid.UUID, post_id: uuid.UUID) -> bool:
        like = await self.get(user_id=user_id, post_id=post_id)
        if like is None:
            return False
        await self.session.delete(like)
        await self.session.flush()
        return True
