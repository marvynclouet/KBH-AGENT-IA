from celery import Celery
from celery.schedules import crontab
from config import settings

celery = Celery(
    "kbh_agents",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["tasks.drive_tasks", "tasks.social_tasks"],
)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Europe/Paris",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Tâches planifiées
celery.conf.beat_schedule = {
    # Classement Drive automatique toutes les 24h à 2h du matin
    "drive-auto-classify": {
        "task": "tasks.drive_tasks.auto_classify",
        "schedule": crontab(hour=2, minute=0),
    },
    # Scan À_Poster/ toutes les heures → programme les vidéos sur Metricool
    "social-auto-post-from-drive": {
        "task": "tasks.social_tasks.auto_post_from_drive",
        "schedule": crontab(minute=0),  # toutes les heures pile
    },
}
