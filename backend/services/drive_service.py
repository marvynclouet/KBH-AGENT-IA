"""
Service Google Drive — upload de fichiers et création de dossiers.
Authentification via OAuth2 refresh token.
"""
import structlog
from config import settings

log = structlog.get_logger()


def _is_configured() -> bool:
    return bool(
        settings.google_client_id
        and settings.google_client_secret
        and settings.google_refresh_token
        and settings.google_drive_root_folder_id
    )


def _build_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=settings.google_refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=["https://www.googleapis.com/auth/drive"],
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _find_or_create_folder(service, name: str, parent_id: str) -> str:
    """Trouve ou crée un dossier dans Drive, retourne son ID."""
    query = (
        f"name='{name}' and mimeType='application/vnd.google-apps.folder'"
        f" and '{parent_id}' in parents and trashed=false"
    )
    results = service.files().list(q=query, fields="files(id)").execute()
    files = results.get("files", [])
    if files:
        return files[0]["id"]

    folder_metadata = {
        "name": name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    folder = service.files().create(body=folder_metadata, fields="id").execute()
    return folder["id"]


def _resolve_folder_path(service, folder_path: str) -> str:
    """
    Résout un chemin de dossier type 'Devis/2026/Juin' depuis la racine KBH.
    Crée les dossiers manquants au passage.
    """
    current_id = settings.google_drive_root_folder_id
    for part in folder_path.split("/"):
        part = part.strip()
        if part:
            current_id = _find_or_create_folder(service, part, current_id)
    return current_id


def _upload_file(file_bytes: bytes, filename: str, folder_id: str, mime_type: str) -> str:
    from googleapiclient.http import MediaInMemoryUpload

    service = _build_service()
    media = MediaInMemoryUpload(file_bytes, mimetype=mime_type, resumable=False)
    file_metadata = {"name": filename, "parents": [folder_id]}
    uploaded = service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id, webViewLink",
    ).execute()

    # Rendre le fichier accessible en lecture
    service.permissions().create(
        fileId=uploaded["id"],
        body={"type": "anyone", "role": "reader"},
    ).execute()

    return uploaded.get("webViewLink", "")


ACLASSER_FOLDER_NAME = "À_Classer"
APOSTER_FOLDER_NAME = "À_Poster"
PUBLIES_FOLDER_NAME = "Publiés"

VIDEO_MIME_TYPES = {
    "video/mp4", "video/quicktime", "video/x-msvideo",
    "video/x-matroska", "video/webm", "video/mpeg",
}


def _find_folder_id(service, name: str, parent_id: str) -> str | None:
    """Trouve un dossier par nom dans un parent, retourne son ID ou None."""
    query = (
        f"name='{name}' and mimeType='application/vnd.google-apps.folder'"
        f" and '{parent_id}' in parents and trashed=false"
    )
    results = service.files().list(q=query, fields="files(id)").execute()
    files = results.get("files", [])
    return files[0]["id"] if files else None


def _list_files_sync(service, folder_id: str) -> list[dict]:
    """Liste les fichiers (non-dossiers) dans un dossier."""
    query = f"'{folder_id}' in parents and mimeType!='application/vnd.google-apps.folder' and trashed=false"
    results = service.files().list(
        q=query,
        fields="files(id, name, mimeType, size, createdTime)",
        pageSize=100,
    ).execute()
    return results.get("files", [])


def _move_file_sync(service, file_id: str, destination_folder_id: str, source_folder_id: str):
    """Déplace un fichier vers un nouveau dossier."""
    service.files().update(
        fileId=file_id,
        addParents=destination_folder_id,
        removeParents=source_folder_id,
        fields="id, parents",
    ).execute()


async def list_files_to_classify() -> list[dict]:
    """
    Liste les fichiers dans le dossier KBH/À_Classer/.
    Retourne une liste de dicts avec id, name, mimeType, size, createdTime.
    """
    if not _is_configured():
        return []

    import asyncio

    def _do():
        service = _build_service()
        root_id = settings.google_drive_root_folder_id
        aclasser_id = _find_folder_id(service, ACLASSER_FOLDER_NAME, root_id)
        if not aclasser_id:
            log.info("drive_aclasser_folder_not_found")
            return []
        return _list_files_sync(service, aclasser_id)

    return await asyncio.to_thread(_do)


async def move_file_to_folder(file_id: str, folder_path: str) -> bool:
    """
    Déplace un fichier depuis À_Classer vers le chemin cible.
    Crée les dossiers manquants. Retourne True si succès.
    """
    if not _is_configured():
        return False

    import asyncio

    def _do() -> bool:
        service = _build_service()
        root_id = settings.google_drive_root_folder_id

        # Trouver le dossier source (À_Classer)
        source_id = _find_folder_id(service, ACLASSER_FOLDER_NAME, root_id)
        if not source_id:
            raise ValueError("Dossier À_Classer introuvable dans Drive")

        # Résoudre/créer le dossier destination
        dest_id = _resolve_folder_path(service, folder_path)

        # Déplacer
        _move_file_sync(service, file_id, dest_id, source_id)
        return True

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:
        log.error("drive_move_error", file_id=file_id, folder=folder_path, error=str(e))
        raise


async def list_videos_to_post() -> list[dict]:
    """
    Liste les vidéos dans le dossier KBH/À_Poster/ (hors sous-dossier Publiés).
    Retourne id, name, mimeType, webContentLink.
    """
    if not _is_configured():
        return []

    import asyncio

    def _do():
        service = _build_service()
        root_id = settings.google_drive_root_folder_id

        aposter_id = _find_folder_id(service, APOSTER_FOLDER_NAME, root_id)
        if not aposter_id:
            log.info("drive_aposter_folder_not_found")
            return []

        # Exclure le sous-dossier Publiés
        publies_id = _find_folder_id(service, PUBLIES_FOLDER_NAME, aposter_id)
        exclusion = f" and '{publies_id}' not in parents" if publies_id else ""

        mime_filter = " or ".join(f"mimeType='{m}'" for m in VIDEO_MIME_TYPES)
        query = f"'{aposter_id}' in parents and ({mime_filter}) and trashed=false{exclusion}"
        results = service.files().list(
            q=query,
            fields="files(id, name, mimeType, size, createdTime)",
            pageSize=50,
        ).execute()
        return results.get("files", [])

    return await asyncio.to_thread(_do)


async def make_file_public(file_id: str) -> str:
    """
    Rend un fichier Drive public et retourne son URL de téléchargement direct.
    """
    if not _is_configured():
        return ""

    import asyncio

    def _do():
        service = _build_service()
        # Vérifier si déjà public
        try:
            perms = service.permissions().list(fileId=file_id, fields="permissions(id,type,role)").execute()
            already_public = any(
                p.get("type") == "anyone" for p in perms.get("permissions", [])
            )
        except Exception:
            already_public = False

        if not already_public:
            service.permissions().create(
                fileId=file_id,
                body={"type": "anyone", "role": "reader"},
            ).execute()

        # URL de téléchargement direct utilisable par Metricool
        return f"https://drive.google.com/uc?export=download&id={file_id}"

    return await asyncio.to_thread(_do)


async def move_to_posted(file_id: str) -> bool:
    """Déplace une vidéo de À_Poster vers À_Poster/Publiés/."""
    if not _is_configured():
        return False

    import asyncio

    def _do():
        service = _build_service()
        root_id = settings.google_drive_root_folder_id

        aposter_id = _find_folder_id(service, APOSTER_FOLDER_NAME, root_id)
        if not aposter_id:
            return False

        publies_id = _find_or_create_folder(service, PUBLIES_FOLDER_NAME, aposter_id)

        service.files().update(
            fileId=file_id,
            addParents=publies_id,
            removeParents=aposter_id,
            fields="id, parents",
        ).execute()
        return True

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:
        log.error("drive_move_to_posted_error", file_id=file_id, error=str(e))
        return False


async def upload_to_drive(
    file_bytes: bytes,
    filename: str,
    folder_path: str,
    mime_type: str = "application/pdf",
) -> str | None:
    """
    Upload un fichier dans Drive sous le chemin donné (relatif à la racine KBH).
    Retourne l'URL de partage ou None si Drive n'est pas configuré.
    """
    if not _is_configured():
        log.info("drive_not_configured", filename=filename)
        return None

    import asyncio

    try:
        def _do_upload() -> str:
            service = _build_service()
            folder_id = _resolve_folder_path(service, folder_path)
            return _upload_file(file_bytes, filename, folder_id, mime_type)

        url = await asyncio.to_thread(_do_upload)
        log.info("drive_upload_success", filename=filename, folder=folder_path, url=url)
        return url
    except Exception as e:
        log.error("drive_upload_error", filename=filename, error=str(e))
        raise
