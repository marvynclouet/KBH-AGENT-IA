"""
Agent Social / Community Manager — Phase 4
Génère des captions et programme des posts via Metricool API.
"""
import time
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import AsyncSessionLocal
from models.client import Client
from models.scheduled_post import ScheduledPost
from models.task_log import TaskLog
from services.claude_service import ask_claude_json
from services.metricool_service import create_post

log = structlog.get_logger()

CAPTION_SYSTEM = """Tu es le Community Manager de KBH, une agence de marketing digital française.
Tu génères des descriptions de posts engageantes pour les clients de KBH sur les réseaux sociaux.

Client : {client_name}
Secteur/contexte : {client_context}
Plateforme : {platform}
Brief du contenu : {brief}

Retourne UNIQUEMENT un JSON valide sans markdown :
{{
  "caption": "texte du post sans les hashtags (3-5 phrases max, ton naturel et engageant)",
  "hashtags": "#hashtag1 #hashtag2 #hashtag3 ...",
  "suggested_time": "HH:MM"
}}

Règles par plateforme :
- Instagram : émotionnel, storytelling, appel à l'action, 10-15 hashtags pertinents
- TikTok : dynamique, accrocheur dès la 1ère ligne, 5-8 hashtags tendance
- LinkedIn : professionnel mais humain, valorise l'expertise, 5-8 hashtags sectoriels

Règles générales :
- Langue française, naturelle, jamais robotique
- Ne jamais inclure les hashtags dans la caption (ils sont séparés)
- suggested_time = heure optimale de publication pour la plateforme
- Instagram/TikTok optimal : 18:30 ou 12:00 · LinkedIn optimal : 09:00 ou 11:00
"""

PLATFORM_DEFAULTS = {
    "instagram": "18:30",
    "tiktok": "18:30",
    "linkedin": "09:00",
    "facebook": "12:00",
    "twitter": "10:00",
    "x": "10:00",
}


def _default_scheduled_at(platform: str, suggested_time: str | None = None) -> datetime:
    """Retourne la date/heure de publication par défaut (demain à l'heure optimale)."""
    time_str = suggested_time or PLATFORM_DEFAULTS.get(platform.lower(), "18:30")
    try:
        h, m = map(int, time_str.split(":"))
    except (ValueError, AttributeError):
        h, m = 18, 30

    tomorrow = datetime.now(tz=timezone.utc) + timedelta(days=1)
    return tomorrow.replace(hour=h, minute=m, second=0, microsecond=0)


def _parse_scheduled_at(date_heure: str | None, platform: str, suggested_time: str | None) -> datetime:
    """Parse la date/heure fournie ou utilise la valeur par défaut."""
    if date_heure:
        try:
            # Format attendu : "2026-06-05 18:30" ou "2026-06-05T18:30"
            for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M"):
                try:
                    dt = datetime.strptime(date_heure.strip(), fmt)
                    return dt.replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
        except Exception:
            pass
    return _default_scheduled_at(platform, suggested_time)


async def _log_action(
    db: AsyncSession,
    action: str,
    status: str,
    input_data: dict | None = None,
    output_data: dict | None = None,
    error_message: str | None = None,
    discord_user: str | None = None,
    duration_ms: int | None = None,
):
    entry = TaskLog(
        agent="social",
        action=action,
        status=status,
        input_data=input_data,
        output_data=output_data,
        error_message=error_message,
        discord_user=discord_user,
        duration_ms=duration_ms,
    )
    db.add(entry)
    await db.commit()


async def handle_post(
    client_name: str,
    brief: str,
    media_url: str | None,
    platform: str,
    scheduled_at: str | None,
    discord_user: str | None = None,
) -> dict:
    start = time.monotonic()
    platform = platform.lower().strip()

    async with AsyncSessionLocal() as db:
        try:
            # 1. Trouver le client en DB (recherche insensible à la casse)
            result = await db.execute(
                select(Client).where(
                    Client.name.ilike(f"%{client_name}%")
                )
            )
            client = result.scalars().first()
            client_context = ""
            client_id = None
            metricool_profile_id = None

            if client:
                client_id = client.id
                metricool_profile_id = client.metricool_profile_id
                client_context = f"Type : {client.type or 'non précisé'}. {client.notes or ''}"
            else:
                log.warning("social_agent_client_not_found", client_name=client_name)

            # 2. Générer caption + hashtags via Claude
            system = CAPTION_SYSTEM.format(
                client_name=client_name,
                client_context=client_context or "Agence marketing / entreprise",
                platform=platform,
                brief=brief,
            )
            caption_data = await ask_claude_json(system, brief)

            caption = caption_data.get("caption", "")
            hashtags = caption_data.get("hashtags", "")
            suggested_time = caption_data.get("suggested_time")

            # 3. Déterminer l'heure de publication
            scheduled_dt = _parse_scheduled_at(scheduled_at, platform, suggested_time)
            scheduled_iso = scheduled_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

            # 4. Appel Metricool (si profil configuré)
            metricool_post_id = None
            full_text = f"{caption}\n\n{hashtags}".strip()

            if metricool_profile_id:
                try:
                    metricool_result = await create_post(
                        blog_id=metricool_profile_id,
                        platform=platform,
                        text=full_text,
                        scheduled_at_iso=scheduled_iso,
                        media_url=media_url,
                    )
                    metricool_post_id = (
                        metricool_result.get("id")
                        or metricool_result.get("postId")
                        or str(metricool_result.get("data", {}).get("id", ""))
                        or None
                    )
                    log.info("metricool_post_created", post_id=metricool_post_id, platform=platform)
                except Exception as me:
                    log.warning("metricool_post_failed", error=str(me), client=client_name)
            else:
                log.info("metricool_no_profile_id", client=client_name)

            # 5. Sauvegarder en base
            post = ScheduledPost(
                client_id=client_id,
                platform=platform,
                caption=caption,
                hashtags=hashtags,
                media_drive_url=media_url,
                metricool_post_id=metricool_post_id,
                scheduled_at=scheduled_dt,
                status="scheduled",
            )
            db.add(post)
            await db.commit()
            await db.refresh(post)

            duration_ms = int((time.monotonic() - start) * 1000)
            await _log_action(
                db, "schedule_post", "success",
                input_data={"client": client_name, "platform": platform, "brief": brief[:300]},
                output_data={
                    "post_id": str(post.id),
                    "metricool_post_id": metricool_post_id,
                    "scheduled_at": scheduled_iso,
                },
                discord_user=discord_user,
                duration_ms=duration_ms,
            )

            return {
                "status": "success",
                "post_id": str(post.id),
                "metricool_post_id": metricool_post_id,
                "client_name": client_name,
                "platform": platform,
                "caption": caption,
                "hashtags": hashtags,
                "scheduled_at": scheduled_dt,
                "scheduled_iso": scheduled_iso,
                "metricool_synced": metricool_post_id is not None,
            }

        except Exception as e:
            log.error("social_agent_post_error", error=str(e))
            await _log_action(
                db, "schedule_post", "error",
                input_data={"client": client_name, "platform": platform},
                error_message=str(e),
                discord_user=discord_user,
            )
            return {"status": "error", "message": f"Erreur Agent Social : {e}"}


KNOWN_PLATFORMS = ["instagram", "tiktok", "linkedin", "facebook", "twitter"]


def _parse_video_filename(filename: str) -> tuple[str, str]:
    """
    Extrait plateforme + brief depuis le nom de fichier.
    Ex: 'instagram_mariage_automne.mp4' → ('instagram', 'mariage automne')
    Ex: 'tiktok_event_corporate.mp4'    → ('tiktok', 'event corporate')
    Ex: 'shooting_mariage.mp4'          → ('instagram', 'shooting mariage')
    """
    import re
    stem = re.sub(r"\.[^.]+$", "", filename).strip()
    parts = re.split(r"[_\-\s]+", stem, maxsplit=1)
    if len(parts) >= 2 and parts[0].lower() in KNOWN_PLATFORMS:
        return parts[0].lower(), parts[1].replace("_", " ").replace("-", " ")
    return "instagram", stem.replace("_", " ").replace("-", " ")


async def handle_auto_post_from_drive(
    client_name: str = "KBH",
    discord_user: str | None = None,
) -> dict:
    """
    Scanne Drive KBH/À_Poster/, génère captions et programme les posts sur Metricool.
    Déplace chaque vidéo traitée dans À_Poster/Publiés/.
    Convention de nommage : {plateforme}_{description}.mp4
    """
    from services.drive_service import list_videos_to_post, make_file_public, move_to_posted

    videos = await list_videos_to_post()
    if not videos:
        return {
            "status": "success",
            "processed": 0,
            "message": "Aucune vidéo dans le dossier KBH/À_Poster/ sur Drive.",
        }

    results = []
    errors = []

    for video in videos:
        file_id = video["id"]
        filename = video["name"]
        try:
            platform, brief = _parse_video_filename(filename)

            media_url = await make_file_public(file_id)
            if not media_url:
                raise ValueError("Impossible d'obtenir l'URL Drive publique")

            result = await handle_post(
                client_name=client_name,
                brief=brief,
                media_url=media_url,
                platform=platform,
                scheduled_at=None,
                discord_user=discord_user,
            )

            if result["status"] == "success":
                await move_to_posted(file_id)
                results.append({
                    "file": filename,
                    "platform": platform,
                    "scheduled_at": result.get("scheduled_iso"),
                    "metricool_synced": result.get("metricool_synced", False),
                    "caption_preview": (result.get("caption") or "")[:100],
                })
            else:
                errors.append({"file": filename, "error": result.get("message", "Erreur")})
        except Exception as e:
            errors.append({"file": filename, "error": str(e)})

    return {
        "status": "success" if not errors else "partial",
        "processed": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors,
    }


async def handle_cancel_post(metricool_post_id: str, discord_user: str | None = None) -> dict:
    """Annule un post programmé sur Metricool et met à jour la DB."""
    from services.metricool_service import delete_post

    async with AsyncSessionLocal() as db:
        try:
            # Trouver en DB
            result = await db.execute(
                select(ScheduledPost).where(ScheduledPost.metricool_post_id == metricool_post_id)
            )
            post = result.scalar_one_or_none()

            # Annuler sur Metricool
            await delete_post(metricool_post_id)

            if post:
                post.status = "cancelled"
                await db.commit()

            return {"status": "success", "message": f"Post `{metricool_post_id}` annulé."}
        except Exception as e:
            log.error("social_agent_cancel_error", error=str(e))
            return {"status": "error", "message": f"Erreur lors de l'annulation : {e}"}
