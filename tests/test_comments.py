from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from tests.conftest import UserFactory

PostFactory = Any


@pytest.mark.anyio
async def test_comment_flow(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    commenter = await create_user(email="commenter@example.com", username="commenter_one")
    post = await create_post(author)

    created = await client.post(
        f"/api/posts/{post['id']}/comments",
        json={"content": "Nice post!"},
        headers=commenter["headers"],
    )
    assert created.status_code == 201, created.text
    comment = created.json()
    assert comment["content"] == "Nice post!"
    assert comment["author_id"] == commenter["id"]
    assert comment["post_id"] == post["id"]

    listed = await client.get(f"/api/posts/{post['id']}/comments")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    detail = await client.get(f"/api/posts/{post['id']}")
    assert len(detail.json()["comments"]) == 1


@pytest.mark.anyio
async def test_unverified_user_cannot_comment(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    unverified = await create_user(email="guest@example.com", username="guest_one", verified=False)
    post = await create_post(author)

    response = await client.post(
        f"/api/posts/{post['id']}/comments",
        json={"content": "I am not verified"},
        headers=unverified["headers"],
    )
    assert response.status_code == 403


@pytest.mark.anyio
async def test_comment_on_missing_post(client: AsyncClient, create_user: UserFactory) -> None:
    account = await create_user(email="user@example.com", username="user_one")

    response = await client.post(
        f"/api/posts/{uuid4()}/comments",
        json={"content": "Where am I?"},
        headers=account["headers"],
    )
    assert response.status_code == 404


@pytest.mark.anyio
@pytest.mark.parametrize("content", ["", "x" * 2001])
async def test_comment_validation(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
    content: str,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    post = await create_post(author)

    response = await client.post(
        f"/api/posts/{post['id']}/comments",
        json={"content": content},
        headers=author["headers"],
    )
    assert response.status_code == 422


@pytest.mark.anyio
async def test_delete_comment_author_only(
    client: AsyncClient,
    create_user: UserFactory,
    create_post: PostFactory,
) -> None:
    author = await create_user(email="author@example.com", username="author_one")
    commenter = await create_user(email="commenter@example.com", username="commenter_one")
    post = await create_post(author)

    created = await client.post(
        f"/api/posts/{post['id']}/comments",
        json={"content": "Nice post!"},
        headers=commenter["headers"],
    )
    comment_id = created.json()["id"]

    forbidden = await client.delete(
        f"/api/posts/{post['id']}/comments/{comment_id}",
        headers=author["headers"],
    )
    assert forbidden.status_code == 403

    deleted = await client.delete(
        f"/api/posts/{post['id']}/comments/{comment_id}",
        headers=commenter["headers"],
    )
    assert deleted.status_code == 204

    missing = await client.delete(
        f"/api/posts/{post['id']}/comments/{comment_id}",
        headers=commenter["headers"],
    )
    assert missing.status_code == 404
