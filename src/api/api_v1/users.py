from typing import Annotated

from fastapi import APIRouter, Depends

from api.dependencies import CurrentUser
from core.exceptions import ConflictError
from db.crud.user import UserCRUD
from schemas.user import UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch("/me", summary="Редактирование профиля текущего пользователя")
async def update_me(
    payload: UserUpdate,
    user: CurrentUser,
    user_crud: Annotated[UserCRUD, Depends()],
) -> UserRead:
    if payload.username is not None and payload.username != user.username:
        if await user_crud.get_by_username(payload.username) is not None:
            raise ConflictError(detail="Username is already taken.")
    updated = await user_crud.update_profile(
        user,
        username=payload.username,
        full_name=payload.full_name,
    )
    return UserRead.model_validate(updated)
