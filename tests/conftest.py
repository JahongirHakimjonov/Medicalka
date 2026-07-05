import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app import create_app
from core.settings import get_settings
from db.dependencies import get_db_session
from db.meta import meta
from db.models import load_all_models
from db.models.user import User

UserFactory = Callable[..., Awaitable[dict[str, Any]]]


@pytest.fixture(scope="session")
async def _engine() -> AsyncGenerator[AsyncEngine, None]:
    settings = get_settings()

    load_all_models()

    engine = create_async_engine(str(settings.postgres_url))
    async with engine.begin() as conn:
        await conn.run_sync(meta.create_all)

    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def dbsession(
    _engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    connection = await _engine.connect()
    trans = await connection.begin()

    session_maker = async_sessionmaker(
        connection,
        expire_on_commit=False,
    )
    session = session_maker()

    try:
        yield session
    finally:
        await session.close()
        await trans.rollback()
        await connection.close()


@pytest.fixture
async def fastapi_app(
    dbsession: AsyncSession,
) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_db_session] = lambda: dbsession
    return application


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(
    fastapi_app: FastAPI,
    anyio_backend: Any,
) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(fastapi_app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        yield client


@pytest.fixture
def create_user(client: AsyncClient, dbsession: AsyncSession) -> UserFactory:
    # Verification is toggled directly in the database, since real email
    # delivery is out of scope for the tests.
    async def _create(
        *,
        email: str,
        username: str,
        full_name: str = "Test User",
        password: str = "password123",
        verified: bool = True,
    ) -> dict[str, Any]:
        register_response = await client.post(
            "/api/auth/register",
            json={
                "email": email,
                "username": username,
                "full_name": full_name,
                "password": password,
            },
        )
        assert register_response.status_code == 201, register_response.text
        user = register_response.json()

        if verified:
            await dbsession.execute(
                update(User).where(User.id == uuid.UUID(user["id"])).values(is_verified=True),
            )
            await dbsession.flush()

        login_response = await client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )
        assert login_response.status_code == 200, login_response.text
        token = login_response.json()["access_token"]

        return {
            "user": user,
            "id": user["id"],
            "password": password,
            "token": token,
            "headers": {"Authorization": f"Bearer {token}"},
        }

    return _create


@pytest.fixture
def create_post(client: AsyncClient) -> Callable[..., Awaitable[dict[str, Any]]]:
    async def _create(
        author: dict[str, Any],
        *,
        title: str = "Hello world",
        content: str = "Some post content",
    ) -> dict[str, Any]:
        response = await client.post(
            "/api/posts",
            json={"title": title, "content": content},
            headers=author["headers"],
        )
        assert response.status_code == 201, response.text
        result: dict[str, Any] = response.json()
        return result

    return _create
