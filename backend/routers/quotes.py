import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.quote import Quote
from models.client import Client
from services.pdf_service import generate_devis_pdf

router = APIRouter()


@router.get("/")
async def list_quotes(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Quote).order_by(Quote.created_at.desc()))
    quotes = result.scalars().all()
    return [
        {
            "id": str(q.id),
            "quote_number": q.quote_number,
            "status": q.status,
            "total_ttc": float(q.total_ttc) if q.total_ttc else None,
            "pdf_drive_url": q.pdf_drive_url,
            "created_at": q.created_at.isoformat() if q.created_at else None,
        }
        for q in quotes
    ]


@router.get("/{quote_id}/pdf")
async def download_quote_pdf(quote_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Quote).where(Quote.id == uuid.UUID(quote_id)))
    quote = result.scalars().first()
    if not quote:
        raise HTTPException(status_code=404, detail="Devis introuvable")

    client_name = "Client"
    if quote.client_id:
        r = await db.execute(select(Client).where(Client.id == quote.client_id))
        client = r.scalars().first()
        if client:
            client_name = client.name

    total_ht = float(quote.total_ht or 0)
    tva_rate = float(quote.tva or 20)

    devis_data = {
        "client_name": client_name,
        "items": quote.items or [],
        "total_ht": total_ht,
        "tva_rate": tva_rate,
        "tva": round(total_ht * tva_rate / 100, 2),
        "total_ttc": float(quote.total_ttc or 0),
    }

    pdf_bytes = await generate_devis_pdf(quote.quote_number, devis_data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{quote.quote_number}.pdf"'},
    )


@router.post("/{quote_id}/accept")
async def accept_quote(quote_id: str):
    """Accepte un devis et génère automatiquement la facture + upload Drive."""
    from sqlalchemy import select as sa_select
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(sa_select(Quote).where(Quote.id == uuid.UUID(quote_id)))
        quote = result.scalars().first()
        if not quote:
            raise HTTPException(status_code=404, detail="Devis introuvable")
        if quote.status == "accepted":
            raise HTTPException(status_code=400, detail="Ce devis a déjà été accepté")

    from agents.commercial_agent import handle_facture
    result = await handle_facture(quote.quote_number, discord_user="dashboard")
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])

    result.pop("pdf_bytes", None)
    return result
