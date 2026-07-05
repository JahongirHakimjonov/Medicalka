from pydantic import EmailStr, Field

from .base import BaseSchema


class LoginRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseSchema):
    access_token: str
    token_type: str = "bearer"  # noqa: S105


class MessageResponse(BaseSchema):
    detail: str
