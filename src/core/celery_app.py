from celery import Celery

from core.settings import get_settings


def create_celery_app() -> Celery:
    settings = get_settings()

    app = Celery(
        settings.app_name,
        broker=settings.celery_broker_url,
        include=["tasks.cleanup"],
    )
    app.conf.update(
        timezone="UTC",
        enable_utc=True,
        broker_connection_retry_on_startup=True,
    )

    beat_schedule: dict[str, dict[str, object]] = {
        "cleanup-unverified-users": {
            "task": "tasks.cleanup.cleanup_unverified_users",
            "schedule": settings.cleanup_interval_seconds,
        },
    }
    if settings.post_ttl_days is not None:
        beat_schedule["cleanup-old-posts"] = {
            "task": "tasks.cleanup.cleanup_old_posts",
            "schedule": settings.cleanup_interval_seconds,
        }
    app.conf.beat_schedule = beat_schedule

    return app


celery_app = create_celery_app()
