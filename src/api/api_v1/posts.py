import uuid
from datetime import datetime
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from api.dependencies import CurrentUser, VerifiedUser
from core.exceptions import ConflictError, ForbiddenError, NotFoundError
from db.crud.comment import CommentCRUD
from db.crud.like import LikeCRUD
from db.crud.post import PostCRUD
from db.models.post import Post
from schemas.comment import CommentCreate, CommentRead
from schemas.post import PostCreate, PostDetail, PostPage, PostRead, PostUpdate

router = APIRouter(prefix="/posts", tags=["Posts"])


async def _get_post_or_404(post_crud: PostCRUD, post_id: uuid.UUID) -> Post:
    post = await post_crud.get_by_id(post_id)
    if post is None:
        raise NotFoundError(detail="Post not found.")
    return post


@router.get("", summary="Список публикаций")
async def list_posts(
    *,
    page: Annotated[int, Query(ge=1, description="Номер страницы")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 10,
    search: Annotated[str | None, Query(max_length=255, description="Поиск по title и content")] = None,
    date_from: Annotated[datetime | None, Query(description="Создано не раньше (ISO)")] = None,
    date_to: Annotated[datetime | None, Query(description="Создано не позже (ISO)")] = None,
    post_crud: Annotated[PostCRUD, Depends()],
) -> PostPage:
    posts, total = await post_crud.get_page(
        page=page,
        page_size=page_size,
        search=search,
        date_from=date_from,
        date_to=date_to,
    )
    return PostPage(
        items=[PostRead.model_validate(post) for post in posts],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", status_code=HTTPStatus.CREATED, summary="Создание публикации")
async def create_post(
    payload: PostCreate,
    user: VerifiedUser,
    post_crud: Annotated[PostCRUD, Depends()],
) -> PostRead:
    post = await post_crud.create(author_id=user.id, title=payload.title, content=payload.content)
    return PostRead.model_validate(post)


@router.get("/{post_id}", summary="Публикация с комментариями")
async def get_post(
    post_id: uuid.UUID,
    post_crud: Annotated[PostCRUD, Depends()],
) -> PostDetail:
    post = await post_crud.get_detail(post_id)
    if post is None:
        raise NotFoundError(detail="Post not found.")
    return PostDetail.model_validate(post)


@router.patch("/{post_id}", summary="Редактирование публикации (только автор)")
async def update_post(
    post_id: uuid.UUID,
    payload: PostUpdate,
    user: VerifiedUser,
    post_crud: Annotated[PostCRUD, Depends()],
) -> PostRead:
    post = await post_crud.get_detail(post_id)
    if post is None:
        raise NotFoundError(detail="Post not found.")
    if post.author_id != user.id:
        raise ForbiddenError(detail="You can edit only your own posts.")
    updated = await post_crud.update(post, title=payload.title, content=payload.content)
    return PostRead.model_validate(updated)


@router.delete("/{post_id}", status_code=HTTPStatus.NO_CONTENT, summary="Удаление публикации (только автор)")
async def delete_post(
    post_id: uuid.UUID,
    user: VerifiedUser,
    post_crud: Annotated[PostCRUD, Depends()],
) -> None:
    post = await _get_post_or_404(post_crud, post_id)
    if post.author_id != user.id:
        raise ForbiddenError(detail="You can delete only your own posts.")
    await post_crud.delete(post)


@router.get("/{post_id}/comments", summary="Комментарии к публикации")
async def list_comments(
    post_id: uuid.UUID,
    post_crud: Annotated[PostCRUD, Depends()],
    comment_crud: Annotated[CommentCRUD, Depends()],
) -> list[CommentRead]:
    await _get_post_or_404(post_crud, post_id)
    comments = await comment_crud.list_by_post(post_id)
    return [CommentRead.model_validate(comment) for comment in comments]


@router.post("/{post_id}/comments", status_code=HTTPStatus.CREATED, summary="Добавить комментарий")
async def create_comment(
    post_id: uuid.UUID,
    payload: CommentCreate,
    user: VerifiedUser,
    post_crud: Annotated[PostCRUD, Depends()],
    comment_crud: Annotated[CommentCRUD, Depends()],
) -> CommentRead:
    await _get_post_or_404(post_crud, post_id)
    comment = await comment_crud.create(post_id=post_id, author_id=user.id, content=payload.content)
    return CommentRead.model_validate(comment)


@router.delete(
    "/{post_id}/comments/{comment_id}",
    status_code=HTTPStatus.NO_CONTENT,
    summary="Удалить комментарий (только автор комментария)",
)
async def delete_comment(
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
    user: VerifiedUser,
    comment_crud: Annotated[CommentCRUD, Depends()],
) -> None:
    comment = await comment_crud.get_by_id(comment_id)
    if comment is None or comment.post_id != post_id:
        raise NotFoundError(detail="Comment not found.")
    if comment.author_id != user.id:
        raise ForbiddenError(detail="You can delete only your own comments.")
    await comment_crud.delete(comment)


@router.post("/{post_id}/like", status_code=HTTPStatus.NO_CONTENT, summary="Поставить лайк")
async def like_post(
    post_id: uuid.UUID,
    user: CurrentUser,
    post_crud: Annotated[PostCRUD, Depends()],
    like_crud: Annotated[LikeCRUD, Depends()],
) -> None:
    post = await _get_post_or_404(post_crud, post_id)
    if post.author_id == user.id:
        raise ForbiddenError(detail="You cannot like your own post.")
    if not await like_crud.add(user_id=user.id, post_id=post_id):
        raise ConflictError(detail="You have already liked this post.")


@router.delete("/{post_id}/like", status_code=HTTPStatus.NO_CONTENT, summary="Убрать лайк")
async def unlike_post(
    post_id: uuid.UUID,
    user: CurrentUser,
    post_crud: Annotated[PostCRUD, Depends()],
    like_crud: Annotated[LikeCRUD, Depends()],
) -> None:
    await _get_post_or_404(post_crud, post_id)
    if not await like_crud.remove(user_id=user.id, post_id=post_id):
        raise NotFoundError(detail="Like not found.")
