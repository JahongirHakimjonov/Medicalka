import pytest
from httpx import AsyncClient

from tests.conftest import UserFactory

REGISTER_PAYLOAD = {
    "email": "michael@example.com",
    "username": "michael",
    "full_name": "Michael Scott",
    "password": "password123",
}


@pytest.mark.anyio
async def test_register_success(client: AsyncClient) -> None:
    response = await client.post("/api/auth/register", json=REGISTER_PAYLOAD)

    assert response.status_code == 201, response.text
    data = response.json()
    assert data["email"] == "michael@example.com"
    assert data["username"] == "michael"
    assert data["full_name"] == "Michael Scott"
    assert data["is_verified"] is False
    assert "id" in data
    assert "password" not in data
    assert "password_hash" not in data


@pytest.mark.anyio
async def test_register_duplicate_email(client: AsyncClient) -> None:
    first = await client.post("/api/auth/register", json=REGISTER_PAYLOAD)
    assert first.status_code == 201

    duplicate = await client.post(
        "/api/auth/register",
        json={**REGISTER_PAYLOAD, "username": "another_name"},
    )
    assert duplicate.status_code == 409


@pytest.mark.anyio
async def test_register_duplicate_username(client: AsyncClient) -> None:
    first = await client.post("/api/auth/register", json=REGISTER_PAYLOAD)
    assert first.status_code == 201

    duplicate = await client.post(
        "/api/auth/register",
        json={**REGISTER_PAYLOAD, "email": "another@example.com"},
    )
    assert duplicate.status_code == 409


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "not-an-email"),
        ("username", "ab"),
        ("username", "bad name!"),
        ("username", "x" * 33),
        ("full_name", "A"),
        ("full_name", "Name123"),
        ("full_name", "N" * 101),
        ("password", "short"),
    ],
)
async def test_register_validation(client: AsyncClient, field: str, value: str) -> None:
    response = await client.post("/api/auth/register", json={**REGISTER_PAYLOAD, field: value})
    assert response.status_code == 422


@pytest.mark.anyio
async def test_login_success(client: AsyncClient) -> None:
    await client.post("/api/auth/register", json=REGISTER_PAYLOAD)

    response = await client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": REGISTER_PAYLOAD["password"]},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["access_token"]
    assert data["token_type"] == "bearer"


@pytest.mark.anyio
async def test_login_wrong_password(client: AsyncClient) -> None:
    await client.post("/api/auth/register", json=REGISTER_PAYLOAD)

    response = await client.post(
        "/api/auth/login",
        json={"email": REGISTER_PAYLOAD["email"], "password": "wrong-password"},
    )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_login_unknown_email(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/login",
        json={"email": "ghost@example.com", "password": "password123"},
    )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_me_with_valid_token(client: AsyncClient, create_user: UserFactory) -> None:
    account = await create_user(email="user@example.com", username="user_one")

    response = await client.get("/api/auth/me", headers=account["headers"])
    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"


@pytest.mark.anyio
async def test_me_with_invalid_token(client: AsyncClient) -> None:
    response = await client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_me_without_token(client: AsyncClient) -> None:
    response = await client.get("/api/auth/me")
    assert response.status_code == 401
