import uuid
from datetime import datetime

from pydantic import Field

from .base import BaseSchema


class CommentCreate(BaseSchema):
    content: str = Field(title="Текст комментария", min_length=1, max_length=2000)


class CommentRead(BaseSchema):
    id: uuid.UUID
    post_id: uuid.UUID
    author_id: uuid.UUID
    content: str
    created_at: datetime
