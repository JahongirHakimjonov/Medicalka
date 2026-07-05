import uuid
from datetime import datetime
from typing import Any

from pydantic import Field, computed_field, field_validator

from .base import BaseSchema
from .comment import CommentRead


def extract_liker_ids(likes: Any) -> Any:
    if isinstance(likes, list):
        return [getattr(like, "user_id", like) for like in likes]
    return likes


class PostCreate(BaseSchema):
    title: str = Field(title="Заголовок", min_length=5, max_length=255)
    content: str = Field(title="Текст публикации", min_length=1, max_length=10_000)


class PostUpdate(BaseSchema):
    title: str | None = Field(default=None, title="Заголовок", min_length=5, max_length=255)
    content: str | None = Field(default=None, title="Текст публикации", min_length=1, max_length=10_000)


class PostRead(BaseSchema):
    id: uuid.UUID
    author_id: uuid.UUID
    title: str
    content: str
    created_at: datetime
    updated_at: datetime
    likes: list[uuid.UUID] = Field(default_factory=list, description="UUID пользователей, лайкнувших публикацию")

    _extract_likes = field_validator("likes", mode="before")(extract_liker_ids)

    @computed_field(description="Количество лайков")  # type: ignore[prop-decorator]
    @property
    def like_count(self) -> int:
        return len(self.likes)


class PostDetail(PostRead):
    comments: list[CommentRead] = Field(default_factory=list)


class PostPage(BaseSchema):
    items: list[PostRead]
    total: int
    page: int
    page_size: int
