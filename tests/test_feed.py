from typing import Any

import pytest
from httpx import AsyncClient

from tests.conftest import UserFactory

PostFactory = Any


@pytest.mark.anyio
async def test_feed_structure(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    michael = await create_user(email="michael@example.com", username="michael")
    kamran = await create_user(email="kamran@example.com", username="kamran")

    michael_post = await create_post(michael, title="hello", content="i love rust")
    await create_post(kamran, title="Uzbekistan", content="tashkent is the capital of uzbekistan")

    liked = await client.post(f"/api/posts/{michael_post['id']}/like", headers=kamran["headers"])
    assert liked.status_code == 204

    response = await client.get("/api/feed")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["total"] == 2

    by_username = {item["username"]: item for item in data["items"]}
    assert set(by_username) == {"michael", "kamran"}

    michael_feed_post = by_username["michael"]["posts"][0]
    assert michael_feed_post["id"] == michael_post["id"]
    assert michael_feed_post["title"] == "hello"
    assert michael_feed_post["content"] == "i love rust"
    assert michael_feed_post["likes"] == [kamran["id"]]

    kamran_feed_post = by_username["kamran"]["posts"][0]
    assert kamran_feed_post["likes"] == []


@pytest.mark.anyio
async def test_feed_includes_users_without_posts(
    client: AsyncClient,
    create_user: UserFactory,
) -> None:
    await create_user(email="silent@example.com", username="silent_user")

    response = await client.get("/api/feed")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["posts"] == []


@pytest.mark.anyio
async def test_feed_pagination(client: AsyncClient, create_user: UserFactory) -> None:
    for index in range(3):
        await create_user(email=f"user{index}@example.com", username=f"user_{index}")

    first_page = await client.get("/api/feed", params={"page": 1, "page_size": 2})
    assert first_page.status_code == 200
    data = first_page.json()
    assert data["total"] == 3
    assert len(data["items"]) == 2

    second_page = await client.get("/api/feed", params={"page": 2, "page_size": 2})
    assert len(second_page.json()["items"]) == 1
