import uuid
from datetime import datetime

from pydantic import EmailStr, Field

from .base import BaseSchema

USERNAME_PATTERN = r"^[A-Za-z0-9_]+$"
FULL_NAME_PATTERN = r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё \-]*$"


class UserCreate(BaseSchema):
    email: EmailStr = Field(title="Email", examples=["user@example.com"])
    username: str = Field(
        title="Имя пользователя",
        min_length=3,
        max_length=32,
        pattern=USERNAME_PATTERN,
        examples=["michael"],
    )
    full_name: str = Field(
        title="Отображаемое имя",
        min_length=2,
        max_length=100,
        pattern=FULL_NAME_PATTERN,
        examples=["Michael Scott"],
    )
    password: str = Field(title="Пароль", min_length=8, max_length=128, examples=["strong-password"])


class UserUpdate(BaseSchema):
    username: str | None = Field(
        default=None,
        title="Имя пользователя",
        min_length=3,
        max_length=32,
        pattern=USERNAME_PATTERN,
    )
    full_name: str | None = Field(
        default=None,
        title="Отображаемое имя",
        min_length=2,
        max_length=100,
        pattern=FULL_NAME_PATTERN,
    )


class UserRead(BaseSchema):
    id: uuid.UUID
    email: EmailStr
    username: str
    full_name: str
    is_verified: bool
    created_at: datetime
    updated_at: datetime
