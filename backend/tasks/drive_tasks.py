import asyncio

import structlog
from celery_app import celery

log = structlog.get_logger()


@celery.task(bind=True, max_retries=3, default_retry_delay=60)
def auto_classify(self):
    """Tâche Celery planifiée (2h00) : classe les fichiers du dossier À_Classer."""
    loop = asyncio.new_event_loop()
    try:
        log.info("drive_auto_classify_started")
        from agents.drive_agent import handle_classement

        result = loop.run_until_complete(
            handle_classement(triggered_by="celery-beat")
        )
        log.info(
            "drive_auto_classify_done",
            classified=result.get("classified", 0),
            errors=result.get("errors", 0),
        )
        return result
    except Exception as exc:
        log.error("drive_auto_classify_error", error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()


@celery.task(bind=True, max_retries=3, default_retry_delay=30)
def classify_now(self):
    """Tâche Celery déclenchée manuellement depuis Discord."""
    loop = asyncio.new_event_loop()
    try:
        from agents.drive_agent import handle_classement

        result = loop.run_until_complete(
            handle_classement(triggered_by="manual-celery")
        )
        return result
    except Exception as exc:
        log.error("drive_classify_now_error", error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()
