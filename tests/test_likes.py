from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from tests.conftest import UserFactory

PostFactory = Any


@pytest.mark.anyio
async def test_like_and_unlike(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    liker = await create_user(email="liker@example.com", username="liker_one")
    post = await create_post(author)

    liked = await client.post(f"/api/posts/{post['id']}/like", headers=liker["headers"])
    assert liked.status_code == 204

    detail = await client.get(f"/api/posts/{post['id']}")
    assert detail.json()["likes"] == [liker["id"]]
    assert detail.json()["like_count"] == 1

    unliked = await client.delete(f"/api/posts/{post['id']}/like", headers=liker["headers"])
    assert unliked.status_code == 204

    detail = await client.get(f"/api/posts/{post['id']}")
    assert detail.json()["likes"] == []


@pytest.mark.anyio
async def test_cannot_like_own_post(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    post = await create_post(author)

    response = await client.post(f"/api/posts/{post['id']}/like", headers=author["headers"])
    assert response.status_code == 403


@pytest.mark.anyio
async def test_cannot_like_twice(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    liker = await create_user(email="liker@example.com", username="liker_one")
    post = await create_post(author)

    first = await client.post(f"/api/posts/{post['id']}/like", headers=liker["headers"])
    assert first.status_code == 204

    second = await client.post(f"/api/posts/{post['id']}/like", headers=liker["headers"])
    assert second.status_code == 409


@pytest.mark.anyio
async def test_unverified_user_can_like(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    unverified = await create_user(email="guest@example.com", username="guest_one", verified=False)
    post = await create_post(author)

    response = await client.post(f"/api/posts/{post['id']}/like", headers=unverified["headers"])
    assert response.status_code == 204


@pytest.mark.anyio
async def test_like_missing_post(client: AsyncClient, create_user: UserFactory) -> None:
    account = await create_user(email="user@example.com", username="user_one")

    response = await client.post(f"/api/posts/{uuid4()}/like", headers=account["headers"])
    assert response.status_code == 404


@pytest.mark.anyio
async def test_unlike_without_like(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    liker = await create_user(email="liker@example.com", username="liker_one")
    post = await create_post(author)

    response = await client.delete(f"/api/posts/{post['id']}/like", headers=liker["headers"])
    assert response.status_code == 404
