import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.celery_app import celery_app
from core.settings import get_settings
from db.crud.post import delete_posts_older_than
from db.crud.user import delete_expired_unverified_users
from db.models import load_all_models

# The worker does not import the API routers, so load every model
# explicitly to let SQLAlchemy resolve inter-model relationships.
load_all_models()


async def _run_with_session(action: Callable[[AsyncSession], Awaitable[int]]) -> int:
    settings = get_settings()
    # A fresh engine per run keeps asyncio event loops isolated between
    # task invocations inside the prefork worker.
    engine = create_async_engine(settings.postgres_url)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session:
            result = await action(session)
            await session.commit()
            return result
    finally:
        await engine.dispose()


@celery_app.task
def cleanup_unverified_users() -> int:
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(hours=settings.unverified_user_ttl_hours)
    deleted = asyncio.run(_run_with_session(lambda session: delete_expired_unverified_users(session, cutoff)))
    logger.info("Cleanup: deleted {} expired unverified users", deleted)
    return deleted


@celery_app.task
def cleanup_old_posts() -> int:
    settings = get_settings()
    if settings.post_ttl_days is None:
        logger.info("Post TTL is not configured, skipping cleanup")
        return 0
    cutoff = datetime.now(UTC) - timedelta(days=settings.post_ttl_days)
    deleted = asyncio.run(_run_with_session(lambda session: delete_posts_older_than(session, cutoff)))
    logger.info("Cleanup: deleted {} posts older than {} days", deleted, settings.post_ttl_days)
    return deleted
