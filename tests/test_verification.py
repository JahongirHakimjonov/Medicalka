import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.crud.user import delete_expired_unverified_users
from db.models.user import User
from db.models.verification import EmailVerificationToken
from tests.conftest import UserFactory


async def _get_verification_token(dbsession: AsyncSession, user_id: str) -> EmailVerificationToken:
    result = await dbsession.execute(
        select(EmailVerificationToken).where(EmailVerificationToken.user_id == uuid.UUID(user_id)),
    )
    return result.scalar_one()


async def _backdate_user(dbsession: AsyncSession, user_id: str, *, hours: int) -> None:
    await dbsession.execute(
        update(User).where(User.id == uuid.UUID(user_id)).values(created_at=datetime.now(UTC) - timedelta(hours=hours)),
    )
    await dbsession.flush()


@pytest.mark.anyio
async def test_verify_email_success(
    client: AsyncClient,
    dbsession: AsyncSession,
    create_user: UserFactory,
) -> None:
    account = await create_user(email="user@example.com", username="user_one", verified=False)
    verification = await _get_verification_token(dbsession, account["id"])

    response = await client.get("/api/auth/verify-email", params={"token": verification.token})
    assert response.status_code == 200, response.text

    me = await client.get("/api/auth/me", headers=account["headers"])
    assert me.json()["is_verified"] is True


@pytest.mark.anyio
async def test_verify_email_invalid_token(client: AsyncClient) -> None:
    response = await client.get("/api/auth/verify-email", params={"token": "definitely-invalid"})
    assert response.status_code == 400


@pytest.mark.anyio
async def test_verify_email_expired_token(
    client: AsyncClient,
    dbsession: AsyncSession,
    create_user: UserFactory,
) -> None:
    account = await create_user(email="user@example.com", username="user_one", verified=False)
    verification = await _get_verification_token(dbsession, account["id"])
    await dbsession.execute(
        update(EmailVerificationToken)
        .where(EmailVerificationToken.id == verification.id)
        .values(expires_at=datetime.now(UTC) - timedelta(hours=1)),
    )
    await dbsession.flush()

    response = await client.get("/api/auth/verify-email", params={"token": verification.token})
    assert response.status_code == 400

    me = await client.get("/api/auth/me", headers=account["headers"])
    assert me.json()["is_verified"] is False


@pytest.mark.anyio
async def test_resend_verification_replaces_token(
    client: AsyncClient,
    dbsession: AsyncSession,
    create_user: UserFactory,
) -> None:
    account = await create_user(email="user@example.com", username="user_one", verified=False)
    old_verification = await _get_verification_token(dbsession, account["id"])
    old_token = old_verification.token

    response = await client.post("/api/auth/resend-verification", headers=account["headers"])
    assert response.status_code == 200

    old_response = await client.get("/api/auth/verify-email", params={"token": old_token})
    assert old_response.status_code == 400

    new_verification = await _get_verification_token(dbsession, account["id"])
    new_response = await client.get("/api/auth/verify-email", params={"token": new_verification.token})
    assert new_response.status_code == 200


@pytest.mark.anyio
async def test_resend_verification_already_verified(
    client: AsyncClient,
    create_user: UserFactory,
) -> None:
    account = await create_user(email="user@example.com", username="user_one", verified=True)

    response = await client.post("/api/auth/resend-verification", headers=account["headers"])
    assert response.status_code == 400


@pytest.mark.anyio
async def test_cleanup_deletes_only_expired_unverified_users(
    client: AsyncClient,
    dbsession: AsyncSession,
    create_user: UserFactory,
) -> None:
    stale = await create_user(email="stale@example.com", username="stale_user", verified=False)
    fresh = await create_user(email="fresh@example.com", username="fresh_user", verified=False)
    verified_old = await create_user(email="old@example.com", username="old_user", verified=True)
    await _backdate_user(dbsession, stale["id"], hours=48)
    await _backdate_user(dbsession, verified_old["id"], hours=48)

    cutoff = datetime.now(UTC) - timedelta(hours=24)
    deleted = await delete_expired_unverified_users(dbsession, cutoff)
    assert deleted == 1

    remaining = (await dbsession.execute(select(User.id))).scalars().all()
    remaining_ids = {str(user_id) for user_id in remaining}
    assert stale["id"] not in remaining_ids
    assert fresh["id"] in remaining_ids
    assert verified_old["id"] in remaining_ids


@pytest.mark.anyio
async def test_admin_cleanup_endpoint(
    client: AsyncClient,
    dbsession: AsyncSession,
    create_user: UserFactory,
) -> None:
    stale = await create_user(email="stale@example.com", username="stale_user", verified=False)
    await _backdate_user(dbsession, stale["id"], hours=48)

    response = await client.post(
        "/api/admin/cleanup-unverified-users",
        headers={"X-Admin-Token": "test-admin-token"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] == 1


@pytest.mark.anyio
async def test_admin_cleanup_wrong_token(client: AsyncClient) -> None:
    response = await client.post(
        "/api/admin/cleanup-unverified-users",
        headers={"X-Admin-Token": "wrong-token"},
    )
    assert response.status_code == 403
