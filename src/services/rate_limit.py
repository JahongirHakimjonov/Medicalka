from functools import cache

from loguru import logger
from redis.asyncio import Redis
from redis.exceptions import RedisError

from core.settings import get_settings


@cache
def get_redis() -> Redis:
    settings = get_settings()
    return Redis.from_url(settings.redis_url)


async def is_login_rate_limited(identifier: str) -> bool:
    settings = get_settings()
    if not settings.login_rate_limit_enabled:
        return False

    key = f"login-attempts:{identifier}"
    try:
        redis = get_redis()
        attempts = await redis.incr(key)
        if attempts == 1:
            await redis.expire(key, settings.login_rate_limit_window_seconds)
    except (OSError, RedisError) as exc:
        logger.warning("Login rate limiter unavailable, allowing request: {}", exc)
        return False
    return attempts > settings.login_rate_limit_attempts
