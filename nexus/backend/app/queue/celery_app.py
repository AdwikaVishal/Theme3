"""
NEXUS — Celery Application
Async-compatible Celery with Redis broker, beat scheduler, and routing.
"""
from celery import Celery

from app.config.settings import get_settings

settings = get_settings()

celery_app = Celery(
    "nexus",
    broker=settings.redis.url,
    backend=settings.redis.url,
    include=[
        "app.queue.tasks",
    ],
)

celery_app.conf.update(
    task_serializer=settings.celery.task_serializer,
    result_serializer=settings.celery.result_serializer,
    accept_content=settings.celery.accept_content,
    task_acks_late=settings.celery.task_acks_late,
    worker_prefetch_multiplier=settings.celery.worker_prefetch_multiplier,
    task_soft_time_limit=settings.celery.task_soft_time_limit,
    task_time_limit=settings.celery.task_time_limit,
    task_routes={
        "app.queue.tasks.run_workflow": {"queue": "workflows"},
        "app.queue.tasks.run_agent": {"queue": "agents"},
        "app.queue.tasks.send_notification": {"queue": "notifications"},
        "app.queue.tasks.heartbeat_check": {"queue": "heartbeat"},
    },
    beat_schedule={
        "heartbeat-monitor": {
            "task": "app.queue.tasks.heartbeat_check",
            "schedule": 30.0,
            "options": {"queue": "heartbeat"},
        },
        "stalled-workflow-recovery": {
            "task": "app.queue.tasks.recover_stalled_workflows",
            "schedule": 60.0,
            "options": {"queue": "heartbeat"},
        },
    },
    timezone="UTC",
    enable_utc=True,
    # Dead letter: route failed tasks to DLQ queue after max retries
    task_reject_on_worker_lost=True,
    task_default_queue="default",
)
