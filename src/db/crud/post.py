import uuid
from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.dependencies import get_db_session
from db.models.post import Post


# asyncpg requires timezone-aware datetimes for timestamptz comparisons.
def _ensure_aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment


async def delete_posts_older_than(session: AsyncSession, cutoff: datetime) -> int:
    result = await session.execute(
        delete(Post).where(Post.created_at < cutoff).returning(Post.id),
    )
    return len(result.scalars().all())


class PostCRUD:
    def __init__(self, session: AsyncSession = Depends(get_db_session)):
        self.session = session

    async def create(self, *, author_id: uuid.UUID, title: str, content: str) -> Post:
        post = Post(author_id=author_id, title=title, content=content)
        self.session.add(post)
        await self.session.flush()
        # Reload with empty collections instead of lazy-loading them on serialization.
        await self.session.refresh(post, attribute_names=["likes", "comments"])
        return post

    async def get_by_id(self, post_id: uuid.UUID) -> Post | None:
        return await self.session.get(Post, post_id)

    async def get_detail(self, post_id: uuid.UUID) -> Post | None:
        result = await self.session.execute(
            select(Post).options(selectinload(Post.comments), selectinload(Post.likes)).where(Post.id == post_id),
        )
        return result.scalar_one_or_none()

    async def get_page(
        self,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> tuple[list[Post], int]:
        query: Select[tuple[Post]] = select(Post)
        if search:
            pattern = f"%{search}%"
            query = query.where(or_(Post.title.ilike(pattern), Post.content.ilike(pattern)))
        if date_from is not None:
            query = query.where(Post.created_at >= _ensure_aware(date_from))
        if date_to is not None:
            query = query.where(Post.created_at <= _ensure_aware(date_to))

        count_result = await self.session.execute(
            select(func.count()).select_from(query.subquery()),
        )
        total = count_result.scalar_one()

        offset = (page - 1) * page_size
        result = await self.session.execute(
            query.options(selectinload(Post.likes))
            .order_by(Post.created_at.desc(), Post.id)
            .offset(offset)
            .limit(page_size),
        )
        return list(result.scalars().all()), total

    async def update(self, post: Post, *, title: str | None = None, content: str | None = None) -> Post:
        if title is not None:
            post.title = title
        if content is not None:
            post.content = content
        await self.session.flush()
        # updated_at is set by the database on UPDATE; reload it eagerly.
        await self.session.refresh(post, attribute_names=["updated_at"])
        return post

    async def delete(self, post: Post) -> None:
        await self.session.delete(post)
        await self.session.flush()
