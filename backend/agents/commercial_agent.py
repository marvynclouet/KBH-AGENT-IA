"""
Agent Commercial — Phase 2
Génère des devis et factures PDF depuis un message Discord en langage naturel.
"""
import time
from datetime import datetime, timedelta

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database import AsyncSessionLocal
from models.client import Client
from models.invoice import Invoice
from models.pricing import Pricing
from models.quote import Quote
from models.task_log import TaskLog
from services.claude_service import ask_claude_json
from services.drive_service import upload_to_drive
from services.pdf_service import generate_devis_pdf, generate_facture_pdf

log = structlog.get_logger()

MOIS_FR = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]

COMMERCIAL_SYSTEM = """Tu es l'agent commercial de KBH, une agence de marketing digital spécialisée en photographie, vidéo et community management.

Grille tarifaire disponible :
{pricing_list}

Analyse la demande et retourne UNIQUEMENT un JSON valide sans markdown :
{{
  "client_type": "mariage" | "corporate" | "ads" | "community_management",
  "client_name": "nom du client si mentionné, sinon null",
  "client_email": "email si mentionné, sinon null",
  "client_phone": "téléphone si mentionné, sinon null",
  "client_company": "société/entreprise si mentionnée, sinon null",
  "client_address": "adresse complète si mentionnée, sinon null",
  "items": [
    {{
      "service": "nom du service",
      "quantity": nombre (ex: 6 pour 6 heures),
      "unit": "heure" | "forfait" | "journée" | "mois",
      "unit_price": prix unitaire HT en euros (nombre),
      "total": quantity * unit_price (nombre)
    }}
  ],
  "total_ht": somme des totaux HT (nombre),
  "tva_rate": 20,
  "tva": total_ht * 0.20 (nombre),
  "total_ttc": total_ht + tva (nombre),
  "delivery_delay": "délai estimé si mentionné, sinon null",
  "notes": "remarques supplémentaires ou null"
}}

Règles :
- Utilise en priorité les prix de la grille tarifaire fournie
- Si un service n'est pas dans la grille, estime un prix cohérent
- Calcule correctement tous les totaux (quantity * unit_price pour chaque item)
- La TVA est toujours 20%
- total_ttc = total_ht * 1.20
- Retourne uniquement du JSON pur, sans texte avant ou après
"""


async def _get_pricing(db: AsyncSession) -> list[dict]:
    result = await db.execute(select(Pricing))
    items = result.scalars().all()
    return [
        {
            "category": p.category,
            "service": p.service_name,
            "unit": p.unit,
            "price": float(p.base_price),
            "description": p.description or "",
        }
        for p in items
    ]


async def _next_quote_number(db: AsyncSession) -> str:
    year = datetime.utcnow().year
    result = await db.execute(
        select(func.count(Quote.id)).where(
            func.extract("year", Quote.created_at) == year
        )
    )
    count = (result.scalar() or 0) + 1
    return f"KBH-{year}-{str(count).zfill(3)}"


async def _next_invoice_number(db: AsyncSession) -> str:
    year = datetime.utcnow().year
    result = await db.execute(
        select(func.count(Invoice.id)).where(
            func.extract("year", Invoice.created_at) == year
        )
    )
    count = (result.scalar() or 0) + 1
    return f"FACT-{year}-{str(count).zfill(3)}"


async def _log_action(
    db: AsyncSession,
    agent: str,
    action: str,
    status: str,
    input_data: dict | None = None,
    output_data: dict | None = None,
    error_message: str | None = None,
    discord_user: str | None = None,
    duration_ms: int | None = None,
):
    entry = TaskLog(
        agent=agent,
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


async def handle_devis(
    message: str,
    extracted_data: dict,
    discord_user: str | None = None,
) -> dict:
    start = time.monotonic()

    async with AsyncSessionLocal() as db:
        try:
            # 1. Récupérer la grille tarifaire
            pricing = await _get_pricing(db)
            pricing_text = "\n".join(
                f"- [{p['category']}] {p['service']} : {p['price']}€/{p['unit']} — {p['description']}"
                for p in pricing
            )

            # 2. Claude analyse et structure le devis
            system = COMMERCIAL_SYSTEM.format(pricing_list=pricing_text)
            devis_data = await ask_claude_json(system, message)

            # 3. Créer/retrouver le client si des infos sont fournies
            client_id = None
            client_info = {}
            client_name_raw = devis_data.get("client_name")
            if client_name_raw:
                # Cherche un client existant par nom
                existing = await db.execute(
                    select(Client).where(Client.name == client_name_raw).limit(1)
                )
                client = existing.scalar_one_or_none()
                if not client:
                    client = Client(
                        name=client_name_raw,
                        email=devis_data.get("client_email"),
                        phone=devis_data.get("client_phone"),
                        company=devis_data.get("client_company"),
                        type=devis_data.get("client_type"),
                        notes=devis_data.get("client_address"),
                    )
                    db.add(client)
                    await db.flush()
                else:
                    # Mise à jour des infos manquantes
                    if not client.email and devis_data.get("client_email"):
                        client.email = devis_data["client_email"]
                    if not client.phone and devis_data.get("client_phone"):
                        client.phone = devis_data["client_phone"]
                    if not client.company and devis_data.get("client_company"):
                        client.company = devis_data["client_company"]
                client_id = client.id
                client_info = {
                    "name": client.name,
                    "email": client.email,
                    "phone": client.phone,
                    "company": client.company,
                    "address": client.notes,
                }

            # 4. Numéro de devis séquentiel
            quote_number = await _next_quote_number(db)

            # 5. Sauvegarde en base
            quote = Quote(
                quote_number=quote_number,
                client_id=client_id,
                status="draft",
                items=devis_data.get("items", []),
                total_ht=devis_data.get("total_ht"),
                tva=devis_data.get("tva_rate", 20),
                total_ttc=devis_data.get("total_ttc"),
                prompt_origin=message,
            )
            db.add(quote)
            await db.commit()
            await db.refresh(quote)

            # 6. Génération PDF
            devis_data["client_info"] = client_info
            pdf_bytes = await generate_devis_pdf(quote_number, devis_data)

            # 6. Upload Drive (optionnel — si credentials configurées)
            now = datetime.utcnow()
            month_name = MOIS_FR[now.month - 1]
            drive_path = f"Devis/{now.year}/{month_name}"
            drive_url = None
            try:
                drive_url = await upload_to_drive(
                    file_bytes=pdf_bytes,
                    filename=f"{quote_number}.pdf",
                    folder_path=drive_path,
                    mime_type="application/pdf",
                )
                if drive_url:
                    quote.pdf_drive_url = drive_url
                    await db.commit()
            except Exception as drive_err:
                log.warning("drive_upload_skipped", error=str(drive_err))

            duration_ms = int((time.monotonic() - start) * 1000)
            await _log_action(
                db, "commercial", "generate_devis", "success",
                input_data={"message": message[:500]},
                output_data={"quote_number": quote_number, "total_ttc": devis_data.get("total_ttc")},
                discord_user=discord_user,
                duration_ms=duration_ms,
            )

            return {
                "status": "success",
                "quote_number": quote_number,
                "quote_id": str(quote.id),
                "devis_data": devis_data,
                "pdf_bytes": pdf_bytes,
                "drive_url": drive_url,
            }

        except Exception as e:
            log.error("commercial_agent_devis_error", error=str(e))
            await _log_action(
                db, "commercial", "generate_devis", "error",
                input_data={"message": message[:500]},
                error_message=str(e),
                discord_user=discord_user,
            )
            return {"status": "error", "message": f"Erreur lors de la génération du devis : {e}"}


async def handle_facture(
    quote_number: str,
    discord_user: str | None = None,
) -> dict:
    start = time.monotonic()

    async with AsyncSessionLocal() as db:
        try:
            # 1. Retrouver le devis
            result = await db.execute(
                select(Quote).where(Quote.quote_number == quote_number)
            )
            quote = result.scalar_one_or_none()
            if not quote:
                return {"status": "error", "message": f"Devis `{quote_number}` introuvable."}

            if quote.status == "accepted":
                return {
                    "status": "error",
                    "message": f"Le devis `{quote_number}` a déjà été converti en facture.",
                }

            # 2. Marquer le devis comme accepté
            quote.status = "accepted"
            await db.commit()

            # 3. Numéro de facture séquentiel
            invoice_number = await _next_invoice_number(db)

            # 4. Récupérer les infos client si lié
            client_name = "Client"
            client_info = {}
            if quote.client_id:
                c_result = await db.execute(
                    select(Client).where(Client.id == quote.client_id)
                )
                client = c_result.scalar_one_or_none()
                if client:
                    client_name = client.name
                    client_info = {
                        "name": client.name,
                        "email": client.email,
                        "phone": client.phone,
                        "company": client.company,
                        "address": client.notes,
                    }

            # 5. Créer la facture en base
            due_date = (datetime.utcnow() + timedelta(days=30)).date()
            invoice = Invoice(
                quote_id=quote.id,
                client_id=quote.client_id,
                invoice_number=invoice_number,
                status="pending",
                due_date=due_date,
                total_ttc=quote.total_ttc,
            )
            db.add(invoice)
            await db.commit()
            await db.refresh(invoice)

            # 6. Données pour le PDF facture
            total_ht = float(quote.total_ht or 0)
            tva_rate = float(quote.tva or 20)
            tva_amount = round(total_ht * tva_rate / 100, 2)
            invoice_data = {
                "quote_number": quote_number,
                "client_name": client_name,
                "items": quote.items,
                "total_ht": total_ht,
                "tva_rate": tva_rate,
                "tva": tva_amount,
                "total_ttc": float(quote.total_ttc or 0),
                "due_date": due_date.strftime("%d/%m/%Y"),
                "client_info": client_info,
            }

            # 7. Génération PDF
            pdf_bytes = await generate_facture_pdf(invoice_number, invoice_data)

            # 8. Upload Drive
            now = datetime.utcnow()
            month_name = MOIS_FR[now.month - 1]
            drive_path = f"Comptabilité/Factures_Ventes/{now.year}/{month_name}"
            drive_url = None
            try:
                drive_url = await upload_to_drive(
                    file_bytes=pdf_bytes,
                    filename=f"{invoice_number}.pdf",
                    folder_path=drive_path,
                    mime_type="application/pdf",
                )
                if drive_url:
                    invoice.pdf_drive_url = drive_url
                    invoice.drive_folder_path = drive_path
                    await db.commit()
            except Exception as drive_err:
                log.warning("drive_upload_invoice_skipped", error=str(drive_err))

            duration_ms = int((time.monotonic() - start) * 1000)
            await _log_action(
                db, "commercial", "generate_facture", "success",
                input_data={"quote_number": quote_number},
                output_data={"invoice_number": invoice_number, "total_ttc": invoice_data["total_ttc"]},
                discord_user=discord_user,
                duration_ms=duration_ms,
            )

            return {
                "status": "success",
                "invoice_number": invoice_number,
                "invoice_id": str(invoice.id),
                "invoice_data": invoice_data,
                "pdf_bytes": pdf_bytes,
                "drive_url": drive_url,
            }

        except Exception as e:
            log.error("commercial_agent_facture_error", error=str(e))
            await _log_action(
                db, "commercial", "generate_facture", "error",
                input_data={"quote_number": quote_number},
                error_message=str(e),
                discord_user=discord_user,
            )
            return {"status": "error", "message": f"Erreur lors de la génération de la facture : {e}"}


async def sync_documents_to_drive(discord_user: str | None = None) -> dict:
    """
    Re-génère et uploade vers Drive tous les devis et factures
    qui n'ont pas encore d'URL Drive (pdf_drive_url est null).
    """
    start = time.monotonic()
    uploaded_quotes = []
    uploaded_invoices = []
    errors = []

    async with AsyncSessionLocal() as db:
        try:
            # Devis sans Drive URL
            q_result = await db.execute(
                select(Quote).where(Quote.pdf_drive_url.is_(None))
            )
            quotes = q_result.scalars().all()

            for quote in quotes:
                try:
                    devis_data = {
                        "items": quote.items or [],
                        "total_ht": float(quote.total_ht or 0),
                        "tva_rate": float(quote.tva or 20),
                        "tva": round(float(quote.total_ht or 0) * float(quote.tva or 20) / 100, 2),
                        "total_ttc": float(quote.total_ttc or 0),
                    }
                    pdf_bytes = await generate_devis_pdf(quote.quote_number, devis_data)
                    created = quote.created_at or datetime.utcnow()
                    month_name = MOIS_FR[created.month - 1]
                    drive_url = await upload_to_drive(
                        file_bytes=pdf_bytes,
                        filename=f"{quote.quote_number}.pdf",
                        folder_path=f"Devis/{created.year}/{month_name}",
                        mime_type="application/pdf",
                    )
                    if drive_url:
                        quote.pdf_drive_url = drive_url
                        uploaded_quotes.append({"number": quote.quote_number, "url": drive_url})
                except Exception as e:
                    errors.append({"doc": quote.quote_number, "error": str(e)})
                    log.error("sync_drive_quote_error", quote=quote.quote_number, error=str(e))

            # Factures sans Drive URL
            i_result = await db.execute(
                select(Invoice).where(Invoice.pdf_drive_url.is_(None))
            )
            invoices = i_result.scalars().all()

            for invoice in invoices:
                try:
                    quote_res = await db.execute(select(Quote).where(Quote.id == invoice.quote_id))
                    quote = quote_res.scalar_one_or_none()
                    if not quote:
                        continue
                    total_ht = float(quote.total_ht or 0)
                    tva_rate = float(quote.tva or 20)
                    invoice_data = {
                        "quote_number": quote.quote_number,
                        "client_name": "Client",
                        "items": quote.items or [],
                        "total_ht": total_ht,
                        "tva_rate": tva_rate,
                        "tva": round(total_ht * tva_rate / 100, 2),
                        "total_ttc": float(invoice.total_ttc or 0),
                        "due_date": invoice.due_date.strftime("%d/%m/%Y") if invoice.due_date else "",
                    }
                    pdf_bytes = await generate_facture_pdf(invoice.invoice_number, invoice_data)
                    created = invoice.created_at or datetime.utcnow()
                    month_name = MOIS_FR[created.month - 1]
                    drive_url = await upload_to_drive(
                        file_bytes=pdf_bytes,
                        filename=f"{invoice.invoice_number}.pdf",
                        folder_path=f"Comptabilité/Factures_Ventes/{created.year}/{month_name}",
                        mime_type="application/pdf",
                    )
                    if drive_url:
                        invoice.pdf_drive_url = drive_url
                        uploaded_invoices.append({"number": invoice.invoice_number, "url": drive_url})
                except Exception as e:
                    errors.append({"doc": invoice.invoice_number, "error": str(e)})
                    log.error("sync_drive_invoice_error", invoice=invoice.invoice_number, error=str(e))

            await db.commit()

            duration_ms = int((time.monotonic() - start) * 1000)
            await _log_action(
                db, "commercial", "sync_drive", "success" if not errors else "partial",
                output_data={"quotes": len(uploaded_quotes), "invoices": len(uploaded_invoices), "errors": len(errors)},
                discord_user=discord_user,
                duration_ms=duration_ms,
            )

            return {
                "status": "success" if not errors else "partial",
                "uploaded_quotes": uploaded_quotes,
                "uploaded_invoices": uploaded_invoices,
                "errors": errors,
            }

        except Exception as e:
            log.error("sync_drive_error", error=str(e))
            return {"status": "error", "message": str(e)}
