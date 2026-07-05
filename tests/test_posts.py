from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from tests.conftest import UserFactory

PostFactory = Any


@pytest.mark.anyio
async def test_unverified_user_cannot_create_post(client: AsyncClient, create_user: UserFactory) -> None:
    account = await create_user(email="user@example.com", username="user_one", verified=False)

    response = await client.post(
        "/api/posts",
        json={"title": "Hello world", "content": "Some content"},
        headers=account["headers"],
    )
    assert response.status_code == 403


@pytest.mark.anyio
async def test_create_post_requires_auth(client: AsyncClient) -> None:
    response = await client.post("/api/posts", json={"title": "Hello world", "content": "Some content"})
    assert response.status_code == 401


@pytest.mark.anyio
async def test_create_and_get_post(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    post = await create_post(author, title="My first post", content="Hello there!")

    assert post["author_id"] == author["id"]
    assert post["likes"] == []
    assert post["like_count"] == 0

    response = await client.get(f"/api/posts/{post['id']}")
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "My first post"
    assert data["content"] == "Hello there!"
    assert data["comments"] == []


@pytest.mark.anyio
async def test_get_missing_post(client: AsyncClient) -> None:
    response = await client.get(f"/api/posts/{uuid4()}")
    assert response.status_code == 404


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("title", "content"),
    [
        ("abc", "valid content"),
        ("x" * 256, "valid content"),
        ("Valid title", "x" * 10_001),
        ("Valid title", ""),
    ],
)
async def test_post_validation(
    client: AsyncClient,
    create_user: UserFactory,
    title: str,
    content: str,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")

    response = await client.post(
        "/api/posts",
        json={"title": title, "content": content},
        headers=author["headers"],
    )
    assert response.status_code == 422


@pytest.mark.anyio
async def test_update_post_author_only(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    other = await create_user(email="other@example.com", username="other_one")
    post = await create_post(author)

    forbidden = await client.patch(
        f"/api/posts/{post['id']}",
        json={"title": "Hacked title"},
        headers=other["headers"],
    )
    assert forbidden.status_code == 403

    updated = await client.patch(
        f"/api/posts/{post['id']}",
        json={"title": "Updated title"},
        headers=author["headers"],
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated title"

    missing = await client.patch(
        f"/api/posts/{uuid4()}",
        json={"title": "Whatever title"},
        headers=author["headers"],
    )
    assert missing.status_code == 404


@pytest.mark.anyio
async def test_delete_post_author_only(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    other = await create_user(email="other@example.com", username="other_one")
    post = await create_post(author)

    forbidden = await client.delete(f"/api/posts/{post['id']}", headers=other["headers"])
    assert forbidden.status_code == 403

    deleted = await client.delete(f"/api/posts/{post['id']}", headers=author["headers"])
    assert deleted.status_code == 204

    missing = await client.get(f"/api/posts/{post['id']}")
    assert missing.status_code == 404


@pytest.mark.anyio
async def test_posts_pagination(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    for index in range(3):
        await create_post(author, title=f"Post number {index}", content="Some content")

    response = await client.get("/api/posts", params={"page": 1, "page_size": 2})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2

    last_page = await client.get("/api/posts", params={"page": 2, "page_size": 2})
    assert len(last_page.json()["items"]) == 1


@pytest.mark.anyio
async def test_posts_search(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    await create_post(author, title="Rust is great", content="i love rust")
    await create_post(author, title="Python post", content="fastapi rocks")
    await create_post(author, title="Random title", content="nothing here")

    by_title = await client.get("/api/posts", params={"search": "rust"})
    assert by_title.json()["total"] == 1
    assert by_title.json()["items"][0]["title"] == "Rust is great"

    by_content = await client.get("/api/posts", params={"search": "fastapi"})
    assert by_content.json()["total"] == 1
    assert by_content.json()["items"][0]["title"] == "Python post"

    nothing = await client.get("/api/posts", params={"search": "golang"})
    assert nothing.json()["total"] == 0


@pytest.mark.anyio
async def test_posts_date_filter(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    await create_post(author)

    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()

    empty_from = await client.get("/api/posts", params={"date_from": future})
    assert empty_from.json()["total"] == 0

    empty_to = await client.get("/api/posts", params={"date_to": past})
    assert empty_to.json()["total"] == 0

    in_range = await client.get("/api/posts", params={"date_from": past, "date_to": future})
    assert in_range.json()["total"] == 1
