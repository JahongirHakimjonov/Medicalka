from datetime import UTC, datetime
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from api.dependencies import CurrentUser
from core.exceptions import BadRequestError, ConflictError, TooManyRequestsError, UnauthorizedError
from core.security import create_access_token, hash_password, verify_password
from db.crud.user import UserCRUD
from db.crud.verification import VerificationCRUD
from schemas.auth import LoginRequest, MessageResponse, TokenResponse
from schemas.user import UserCreate, UserRead
from services.email import send_verification_email
from services.rate_limit import is_login_rate_limited

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", status_code=HTTPStatus.CREATED, summary="Регистрация пользователя")
async def register(
    payload: UserCreate,
    user_crud: Annotated[UserCRUD, Depends()],
    verification_crud: Annotated[VerificationCRUD, Depends()],
) -> UserRead:
    if await user_crud.get_by_email(payload.email) is not None:
        raise ConflictError(detail="User with this email already exists.")
    if await user_crud.get_by_username(payload.username) is not None:
        raise ConflictError(detail="Username is already taken.")

    user = await user_crud.create(
        email=payload.email,
        username=payload.username,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    verification = await verification_crud.create_for_user(user.id)
    send_verification_email(user.email, verification.token)
    return UserRead.model_validate(user)


@router.post("/login", summary="Вход по email и паролю")
async def login(
    payload: LoginRequest,
    request: Request,
    user_crud: Annotated[UserCRUD, Depends()],
) -> TokenResponse:
    client_host = request.client.host if request.client else "unknown"
    if await is_login_rate_limited(f"{client_host}:{payload.email}"):
        raise TooManyRequestsError(detail="Too many login attempts, try again later.")

    user = await user_crud.get_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError(detail="Invalid email or password.")
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", summary="Текущий пользователь")
async def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.get("/verify-email", summary="Подтверждение email по токену")
async def verify_email(
    token: Annotated[str, Query(description="Токен из письма", max_length=64)],
    user_crud: Annotated[UserCRUD, Depends()],
    verification_crud: Annotated[VerificationCRUD, Depends()],
) -> MessageResponse:
    verification = await verification_crud.get_by_token(token)
    if verification is None:
        raise BadRequestError(detail="Invalid verification token.")
    if verification.expires_at < datetime.now(UTC):
        raise BadRequestError(detail="Verification token has expired.")

    user = await user_crud.get_by_id(verification.user_id)
    if user is None:
        raise BadRequestError(detail="User no longer exists.")
    await user_crud.mark_verified(user)
    await verification_crud.delete(verification)
    return MessageResponse(detail="Email verified successfully.")


@router.post("/resend-verification", summary="Повторно отправить ссылку подтверждения")
async def resend_verification(
    user: CurrentUser,
    verification_crud: Annotated[VerificationCRUD, Depends()],
) -> MessageResponse:
    if user.is_verified:
        raise BadRequestError(detail="Email is already verified.")
    verification = await verification_crud.create_for_user(user.id)
    send_verification_email(user.email, verification.token)
    return MessageResponse(detail="Verification email sent.")
