from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.exceptions import ForbiddenError, UnauthorizedError
from core.security import decode_access_token
from db.crud.user import UserCRUD
from db.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    user_crud: Annotated[UserCRUD, Depends()],
) -> User:
    if credentials is None:
        raise UnauthorizedError(detail="Missing authorization header.")
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise UnauthorizedError(detail="Invalid or expired token.")
    user = await user_crud.get_by_id(user_id)
    if user is None:
        raise UnauthorizedError(detail="User not found.")
    return user


async def get_verified_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if not user.is_verified:
        raise ForbiddenError(detail="Email verification required.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
VerifiedUser = Annotated[User, Depends(get_verified_user)]
