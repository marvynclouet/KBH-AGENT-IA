import asyncio

import structlog
from celery_app import celery

log = structlog.get_logger()


@celery.task(bind=True, max_retries=3, default_retry_delay=60)
def schedule_post(self, post_id: str):
    """
    Tâche Celery : synchronise un post avec Metricool après sa création en DB.
    Utilisé pour les posts créés sans profil Metricool au moment de la création.
    """
    loop = asyncio.new_event_loop()
    try:
        log.info("social_schedule_post_started", post_id=post_id)
        import uuid
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.scheduled_post import ScheduledPost
        from services.metricool_service import create_post

        async def _sync():
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(ScheduledPost).where(ScheduledPost.id == uuid.UUID(post_id))
                )
                post = result.scalar_one_or_none()
                if not post or post.metricool_post_id:
                    return {"status": "skipped", "reason": "post not found or already synced"}

                full_text = f"{post.caption or ''}\n\n{post.hashtags or ''}".strip()
                scheduled_iso = post.scheduled_at.strftime("%Y-%m-%dT%H:%M:%SZ")

                # Récupérer le metricool_profile_id du client
                from models.client import Client
                profile_id = None
                if post.client_id:
                    c_result = await db.execute(
                        select(Client).where(Client.id == post.client_id)
                    )
                    client = c_result.scalar_one_or_none()
                    if client:
                        profile_id = client.metricool_profile_id

                if not profile_id:
                    return {"status": "skipped", "reason": "no metricool_profile_id"}

                metricool_result = await create_post(
                    blog_id=profile_id,
                    platform=post.platform,
                    text=full_text,
                    scheduled_at_iso=scheduled_iso,
                    media_url=post.media_drive_url,
                )
                post_metricool_id = (
                    metricool_result.get("id")
                    or metricool_result.get("postId")
                    or None
                )
                if post_metricool_id:
                    post.metricool_post_id = post_metricool_id
                    await db.commit()

                return {"status": "success", "metricool_post_id": post_metricool_id}

        result = loop.run_until_complete(_sync())
        log.info("social_schedule_post_done", post_id=post_id, result=result)
        return result

    except Exception as exc:
        log.error("social_schedule_post_error", post_id=post_id, error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()


@celery.task(bind=True, max_retries=3, default_retry_delay=60)
def auto_post_from_drive(self, client_name: str = "KBH"):
    """
    Tâche Celery planifiée : scanne KBH/À_Poster/ sur Drive,
    génère les captions via Claude et programme chaque vidéo sur Metricool.
    """
    loop = asyncio.new_event_loop()
    try:
        log.info("social_auto_post_started")
        from agents.social_agent import handle_auto_post_from_drive

        result = loop.run_until_complete(
            handle_auto_post_from_drive(client_name=client_name, discord_user="celery-beat")
        )
        log.info(
            "social_auto_post_done",
            processed=result.get("processed", 0),
            errors=result.get("errors", 0),
        )
        return result
    except Exception as exc:
        log.error("social_auto_post_error", error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()


@celery.task(bind=True, max_retries=3, default_retry_delay=30)
def cancel_post(self, metricool_post_id: str):
    """Tâche Celery : annule un post sur Metricool."""
    loop = asyncio.new_event_loop()
    try:
        from agents.social_agent import handle_cancel_post
        result = loop.run_until_complete(handle_cancel_post(metricool_post_id))
        return result
    except Exception as exc:
        log.error("social_cancel_post_error", metricool_post_id=metricool_post_id, error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()
