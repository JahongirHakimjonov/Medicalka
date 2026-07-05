import uuid

from pydantic import Field, field_validator

from .base import BaseSchema
from .post import extract_liker_ids


class FeedPost(BaseSchema):
    id: uuid.UUID
    title: str
    content: str
    likes: list[uuid.UUID] = Field(default_factory=list)

    _extract_likes = field_validator("likes", mode="before")(extract_liker_ids)


class FeedUser(BaseSchema):
    username: str
    posts: list[FeedPost] = Field(default_factory=list)


class FeedPage(BaseSchema):
    items: list[FeedUser]
    total: int
    page: int
    page_size: int
