import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.invoice import Invoice
from models.quote import Quote
from models.client import Client
from services.pdf_service import generate_facture_pdf

router = APIRouter()


@router.get("/")
async def list_invoices(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Invoice).order_by(Invoice.created_at.desc()))
    invoices = result.scalars().all()
    return [
        {
            "id": str(i.id),
            "invoice_number": i.invoice_number,
            "status": i.status,
            "total_ttc": float(i.total_ttc) if i.total_ttc else None,
            "due_date": i.due_date.isoformat() if i.due_date else None,
            "paid_at": i.paid_at.isoformat() if i.paid_at else None,
            "pdf_drive_url": i.pdf_drive_url,
        }
        for i in invoices
    ]


@router.patch("/{invoice_id}/mark-paid")
async def mark_invoice_paid(invoice_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Invoice).where(Invoice.id == uuid.UUID(invoice_id)))
    invoice = result.scalars().first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Facture introuvable")
    if invoice.status == "paid":
        raise HTTPException(status_code=400, detail="Facture déjà marquée comme payée")
    invoice.status = "paid"
    invoice.paid_at = datetime.utcnow()
    await db.commit()
    return {
        "id": str(invoice.id),
        "invoice_number": invoice.invoice_number,
        "status": invoice.status,
        "paid_at": invoice.paid_at.isoformat(),
    }


@router.get("/{invoice_id}/pdf")
async def download_invoice_pdf(invoice_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Invoice).where(Invoice.id == uuid.UUID(invoice_id)))
    invoice = result.scalars().first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Facture introuvable")

    client_name = "Client"
    items = []
    total_ht = 0.0
    tva_rate = 20.0
    quote_number = ""

    if invoice.quote_id:
        r = await db.execute(select(Quote).where(Quote.id == invoice.quote_id))
        quote = r.scalars().first()
        if quote:
            items = quote.items or []
            total_ht = float(quote.total_ht or 0)
            tva_rate = float(quote.tva or 20)
            quote_number = quote.quote_number
            if quote.client_id:
                rc = await db.execute(select(Client).where(Client.id == quote.client_id))
                client = rc.scalars().first()
                if client:
                    client_name = client.name

    total_ttc = float(invoice.total_ttc or 0)

    invoice_data = {
        "client_name": client_name,
        "quote_number": quote_number,
        "items": items,
        "total_ht": total_ht,
        "tva_rate": tva_rate,
        "tva": round(total_ht * tva_rate / 100, 2),
        "total_ttc": total_ttc,
        "due_date": invoice.due_date.strftime("%d/%m/%Y") if invoice.due_date else "",
    }

    pdf_bytes = await generate_facture_pdf(invoice.invoice_number, invoice_data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{invoice.invoice_number}.pdf"'},
    )
