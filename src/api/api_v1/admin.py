import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header

from core.exceptions import ForbiddenError
from core.settings import get_settings
from db.crud.user import UserCRUD
from schemas.admin import CleanupResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


def check_admin_token(x_admin_token: Annotated[str, Header()] = "") -> None:
    settings = get_settings()
    if not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise ForbiddenError(detail="Invalid admin token.")


@router.post(
    "/cleanup-unverified-users",
    summary="Удалить просроченных неверифицированных пользователей",
    dependencies=[Depends(check_admin_token)],
)
async def cleanup_unverified_users(user_crud: Annotated[UserCRUD, Depends()]) -> CleanupResponse:
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(hours=settings.unverified_user_ttl_hours)
    deleted = await user_crud.delete_expired_unverified(cutoff)
    return CleanupResponse(deleted=deleted)
