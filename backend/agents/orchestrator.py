import structlog
from services.claude_service import ask_claude_json

log = structlog.get_logger()

ORCHESTRATOR_SYSTEM = """Tu es l'orchestrateur d'un système multi-agents pour KBH, une agence de marketing digital.
KBH propose : photographie/vidéo (mariages, corporate, ads) et community management.

Analyse le message reçu et retourne UNIQUEMENT un JSON valide, sans markdown, sans explication :
{
  "agent": "commercial" | "drive" | "social" | "orchestrator" | "unknown",
  "intent": string,
  "confidence": 0.0-1.0,
  "extracted_data": {}
}

Règles de routing :

agent "commercial" :
- intent "devis"      : demande de génération de devis (photo, vidéo, mariage, corporate, prestation, prix)
- intent "facture"    : transformer un devis en facture, générer une facture
- intent "liste"      : lister les devis/factures en attente ou récents
- intent "tarifs"     : consulter la grille tarifaire, connaître les prix
- intent "sync_drive" : synchroniser/uploader les devis et factures vers Google Drive

agent "drive" :
- intent "classement" : trier/classer des fichiers Google Drive (dossier À_Classer)

agent "social" :
- intent "post" : programmer un post sur Instagram, LinkedIn, TikTok…

agent "orchestrator" :
- intent "add_client"    : ajouter un nouveau client (nom, email, téléphone, entreprise, type)
- intent "edit_client"   : modifier les infos d'un client existant
- intent "liste_clients" : lister/voir/afficher les clients
- intent "add_pricing"   : ajouter un nouveau service à la grille tarifaire
- intent "edit_pricing"  : modifier le prix ou les infos d'un service existant
- intent "delete_pricing": supprimer un service de la grille tarifaire
- intent "rapport"       : rapport CA, chiffre d'affaires, activité, statistiques globales
- intent "status"        : vérifier l'état du système/des agents

agent "unknown" + intent "autre" : message incompréhensible ou hors sujet

IMPORTANT :
- "facture" et "sync_drive" → toujours "commercial", jamais "drive"
- Tout ce qui concerne la gestion de l'agence (clients, tarifs, rapports) → "orchestrator"

Dans extracted_data, extrais toutes les infos utiles :
- Pour client : name, email, phone, company, type (particulier/entreprise), notes
- Pour pricing : service_name, category, base_price, unit, description
- Pour rapport : period (mois/semaine/tout)
"""


async def route_message(
    message: str,
    channel_hint: str | None = None,
    discord_user: str | None = None,
) -> dict:
    """
    Analyse un message et retourne le routing vers le bon agent.
    channel_hint : 'commercial' | 'drive' | 'social' | None
    """
    context = f"Channel Discord : #{channel_hint}\n\n" if channel_hint else ""
    user_input = f"{context}Message : {message}"

    try:
        result = await ask_claude_json(ORCHESTRATOR_SYSTEM, user_input)
        log.info(
            "orchestrator_routed",
            agent=result.get("agent"),
            intent=result.get("intent"),
            confidence=result.get("confidence"),
            discord_user=discord_user,
        )
        return result
    except Exception as e:
        log.error("orchestrator_error", error=str(e), message=message[:200])
        return {
            "agent": "unknown",
            "intent": "autre",
            "confidence": 0.0,
            "extracted_data": {},
            "error": str(e),
        }
