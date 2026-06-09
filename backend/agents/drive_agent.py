"""
Agent Drive — Phase 3
Trie et classe automatiquement les documents dans Google Drive.
"""
import time

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from database import AsyncSessionLocal
from models.task_log import TaskLog
from services.claude_service import ask_claude_json
from services.drive_service import list_files_to_classify, move_file_to_folder

log = structlog.get_logger()

CLASSIFIER_SYSTEM = """Tu es l'agent Drive de KBH, une agence de marketing digital.
Tu analyses les noms et métadonnées de fichiers pour déterminer où les classer dans Google Drive.

Structure Drive cible (chemins relatifs à la racine KBH) :
- Comptabilité/Factures_Ventes/{année}/{mois}   → factures émises par KBH (ventes)
- Comptabilité/Factures_Achats/{année}/{mois}    → factures reçues par KBH (fournisseurs)
- Comptabilité/Relevés_Compte/{année}/{mois}     → relevés bancaires
- Devis/{année}/{mois}                            → devis KBH
- Clients/{NomClient}                             → fichiers projets clients

Retourne UNIQUEMENT un JSON valide sans markdown :
{
  "type": "facture_vente" | "facture_achat" | "releve_compte" | "devis" | "client" | "autre",
  "destination_path": "chemin complet relatif à la racine KBH (ex: Comptabilité/Factures_Ventes/2026/Juin)",
  "confidence": 0.0-1.0,
  "reasoning": "explication courte en français"
}

Règles :
- Utilise le nom du fichier pour déduire le type (ex: FACT, facture, devis, KBH-, relevé, RIB)
- Pour les mois, utilise le nom français : Janvier, Février, Mars, Avril, Mai, Juin, Juillet, Août, Septembre, Octobre, Novembre, Décembre
- Si la date n'est pas dans le nom, utilise l'année et le mois courants
- Si type "autre" ou confidence < 0.5, utilise "Divers/{année}" comme destination
- Ne retourne que du JSON pur
"""

MOIS_FR = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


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
        agent="drive",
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


async def _classify_file(file: dict) -> dict:
    """Appelle Claude pour déterminer la destination d'un fichier."""
    from datetime import datetime

    now = datetime.utcnow()
    context = (
        f"Nom du fichier : {file['name']}\n"
        f"Type MIME : {file.get('mimeType', 'inconnu')}\n"
        f"Date de création : {file.get('createdTime', 'inconnue')}\n"
        f"Date actuelle : {now.strftime('%d/%m/%Y')} ({MOIS_FR[now.month - 1]} {now.year})"
    )
    return await ask_claude_json(CLASSIFIER_SYSTEM, context)


async def handle_classement(
    discord_user: str | None = None,
    triggered_by: str = "discord",
) -> dict:
    """
    Scanne le dossier À_Classer et range chaque fichier au bon endroit.
    Retourne un résumé des actions effectuées.
    """
    start = time.monotonic()
    results = []
    errors = []

    async with AsyncSessionLocal() as db:
        try:
            # 1. Lister les fichiers à classer
            files = await list_files_to_classify()

            if not files:
                msg = "Le dossier À_Classer est vide ou Google Drive n'est pas configuré."
                log.info("drive_aclasser_empty", triggered_by=triggered_by)
                await _log_action(
                    db, "classement", "success",
                    input_data={"triggered_by": triggered_by},
                    output_data={"files_classified": 0, "message": msg},
                    discord_user=discord_user,
                    duration_ms=int((time.monotonic() - start) * 1000),
                )
                return {"status": "success", "classified": 0, "results": [], "message": msg}

            log.info("drive_classement_started", file_count=len(files), triggered_by=triggered_by)

            # 2. Classifier chaque fichier
            for file in files:
                file_start = time.monotonic()
                try:
                    classification = await _classify_file(file)
                    destination = classification.get("destination_path", "Divers")
                    confidence = classification.get("confidence", 0.0)
                    reasoning = classification.get("reasoning", "")

                    # 3. Déplacer le fichier
                    moved = await move_file_to_folder(file["id"], destination)

                    file_result = {
                        "file": file["name"],
                        "destination": destination,
                        "confidence": confidence,
                        "reasoning": reasoning,
                        "moved": moved,
                    }
                    results.append(file_result)
                    log.info(
                        "drive_file_classified",
                        file=file["name"],
                        destination=destination,
                        confidence=confidence,
                        duration_ms=int((time.monotonic() - file_start) * 1000),
                    )

                except Exception as e:
                    err = {"file": file["name"], "error": str(e)}
                    errors.append(err)
                    log.error("drive_file_classify_error", file=file["name"], error=str(e))

            duration_ms = int((time.monotonic() - start) * 1000)
            await _log_action(
                db, "classement", "success" if not errors else "partial",
                input_data={"triggered_by": triggered_by, "file_count": len(files)},
                output_data={"classified": len(results), "errors": len(errors)},
                discord_user=discord_user,
                duration_ms=duration_ms,
            )

            return {
                "status": "success" if not errors else "partial",
                "classified": len(results),
                "errors": len(errors),
                "results": results,
                "error_details": errors,
                "duration_ms": duration_ms,
            }

        except Exception as e:
            log.error("drive_agent_error", error=str(e))
            await _log_action(
                db, "classement", "error",
                error_message=str(e),
                discord_user=discord_user,
                duration_ms=int((time.monotonic() - start) * 1000),
            )
            return {"status": "error", "message": f"Erreur Agent Drive : {e}"}
