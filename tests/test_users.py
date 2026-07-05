import pytest
from httpx import AsyncClient

from tests.conftest import UserFactory


@pytest.mark.anyio
async def test_update_profile(client: AsyncClient, create_user: UserFactory) -> None:
    account = await create_user(email="user@example.com", username="old_username")

    response = await client.patch(
        "/api/users/me",
        json={"username": "new_username", "full_name": "New Name"},
        headers=account["headers"],
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["username"] == "new_username"
    assert data["full_name"] == "New Name"


@pytest.mark.anyio
async def test_update_username_conflict(client: AsyncClient, create_user: UserFactory) -> None:
    await create_user(email="first@example.com", username="taken_name")
    second = await create_user(email="second@example.com", username="second_name")

    response = await client.patch(
        "/api/users/me",
        json={"username": "taken_name"},
        headers=second["headers"],
    )
    assert response.status_code == 409


@pytest.mark.anyio
async def test_update_profile_invalid_username(client: AsyncClient, create_user: UserFactory) -> None:
    account = await create_user(email="user@example.com", username="user_one")

    response = await client.patch(
        "/api/users/me",
        json={"username": "bad name!"},
        headers=account["headers"],
    )
    assert response.status_code == 422


@pytest.mark.anyio
async def test_update_profile_requires_auth(client: AsyncClient) -> None:
    response = await client.patch("/api/users/me", json={"full_name": "New Name"})
    assert response.status_code == 401
