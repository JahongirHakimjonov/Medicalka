import uuid

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.dependencies import get_db_session
from db.models.comment import Comment


class CommentCRUD:
    def __init__(self, session: AsyncSession = Depends(get_db_session)):
        self.session = session

    async def create(self, *, post_id: uuid.UUID, author_id: uuid.UUID, content: str) -> Comment:
        comment = Comment(post_id=post_id, author_id=author_id, content=content)
        self.session.add(comment)
        await self.session.flush()
        return comment

    async def get_by_id(self, comment_id: uuid.UUID) -> Comment | None:
        return await self.session.get(Comment, comment_id)

    async def list_by_post(self, post_id: uuid.UUID) -> list[Comment]:
        result = await self.session.execute(
            select(Comment).where(Comment.post_id == post_id).order_by(Comment.created_at, Comment.id),
        )
        return list(result.scalars().all())

    async def delete(self, comment: Comment) -> None:
        await self.session.delete(comment)
        await self.session.flush()
