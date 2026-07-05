from typing import Annotated

from fastapi import APIRouter, Depends, Query

from db.crud.user import UserCRUD
from schemas.feed import FeedPage, FeedUser

router = APIRouter(tags=["Feed"])


@router.get("/feed", summary="Общий список пользователей и их публикаций")
async def get_feed(
    *,
    page: Annotated[int, Query(ge=1, description="Номер страницы")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Размер страницы (по пользователям)")] = 10,
    user_crud: Annotated[UserCRUD, Depends()],
) -> FeedPage:
    users, total = await user_crud.get_feed_page(page=page, page_size=page_size)
    return FeedPage(
        items=[FeedUser.model_validate(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
    )
