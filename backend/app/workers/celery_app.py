from celery import Celery

from app.core.config import settings

broker = settings.CELERY_BROKER_URL or settings.REDIS_URL or "memory://"
backend = settings.CELERY_RESULT_BACKEND or settings.REDIS_URL or "cache+memory://"

celery_app = Celery("ping_workers", broker=broker, backend=backend)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=not settings.celery_configured,
)
