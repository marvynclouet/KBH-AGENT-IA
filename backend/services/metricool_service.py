"""
Service Metricool — wrapper API pour la programmation de posts réseaux sociaux.
Documentation API : https://app.metricool.com/api/v2
"""
import structlog
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from config import settings

log = structlog.get_logger()

BASE_URL = "https://app.metricool.com/api/v2"
TIMEOUT = 30

# Plateformes supportées par Metricool
PLATFORM_MAP = {
    "instagram": "instagram",
    "tiktok": "tiktok",
    "linkedin": "linkedin",
    "facebook": "facebook",
    "twitter": "twitter",
    "x": "twitter",
}


def _is_configured() -> bool:
    return bool(settings.metricool_api_key and settings.metricool_username)


def _headers() -> dict:
    # Metricool v2 — ne jamais logger ces headers
    return {
        "Authorization": f"Bearer {settings.metricool_api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def get_profiles() -> list[dict]:
    """
    Récupère les profils réseaux sociaux connectés au compte Metricool.
    Retourne une liste de profils avec id, network, username.
    """
    if not _is_configured():
        log.info("metricool_not_configured")
        return []

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(
            f"{BASE_URL}/user/profile",
            headers=_headers(),
            params={"user": settings.metricool_username},
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else data.get("data", [])


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def create_post(
    blog_id: str,
    platform: str,
    text: str,
    scheduled_at_iso: str,
    media_url: str | None = None,
) -> dict:
    """
    Crée un post programmé sur Metricool.

    Args:
        blog_id: ID du profil Metricool du client (metricool_profile_id)
        platform: 'instagram' | 'tiktok' | 'linkedin' | etc.
        text: caption + hashtags
        scheduled_at_iso: date/heure ISO 8601 UTC (ex: '2026-06-05T18:30:00Z')
        media_url: URL Google Drive du média (optionnel)

    Returns:
        dict avec 'id' du post créé sur Metricool.
    """
    if not _is_configured():
        log.info("metricool_not_configured_post_skipped")
        return {}

    network = PLATFORM_MAP.get(platform.lower(), platform.lower())

    # Corps de la requête — adapter selon la version API Metricool utilisée
    payload: dict = {
        "blogId": blog_id,
        "networks": [network],
        "text": text,
        "scheduledAt": scheduled_at_iso,
    }
    if media_url:
        payload["media"] = [{"url": media_url}]

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.post(
            f"{BASE_URL}/posts",
            headers=_headers(),
            params={"user": settings.metricool_username},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, dict) else {"data": data}


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def list_posts(blog_id: str | None = None) -> list[dict]:
    """Liste les posts programmés sur Metricool."""
    if not _is_configured():
        return []

    params: dict = {"user": settings.metricool_username}
    if blog_id:
        params["blogId"] = blog_id

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(
            f"{BASE_URL}/posts",
            headers=_headers(),
            params=params,
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else data.get("data", [])


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def delete_post(post_id: str) -> bool:
    """Annule un post programmé sur Metricool."""
    if not _is_configured():
        return False

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.delete(
            f"{BASE_URL}/posts/{post_id}",
            headers=_headers(),
            params={"user": settings.metricool_username},
        )
        resp.raise_for_status()
        return True
