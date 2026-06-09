import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from database import get_db
from models.pricing import Pricing

router = APIRouter()


class PricingCreate(BaseModel):
    category: str
    service_name: str
    unit: str | None = None
    base_price: float
    description: str | None = None
    options: dict | None = None


@router.get("/")
async def list_pricing(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pricing).order_by(Pricing.category, Pricing.service_name))
    items = result.scalars().all()
    return [
        {
            "id": str(p.id),
            "category": p.category,
            "service_name": p.service_name,
            "unit": p.unit,
            "base_price": float(p.base_price),
            "description": p.description,
            "options": p.options,
        }
        for p in items
    ]


@router.post("/")
async def create_pricing(data: PricingCreate, db: AsyncSession = Depends(get_db)):
    item = Pricing(**data.model_dump())
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return {"id": str(item.id), "service_name": item.service_name}


@router.put("/{pricing_id}")
async def update_pricing(pricing_id: uuid.UUID, data: PricingCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pricing).where(Pricing.id == pricing_id))
    item = result.scalar_one_or_none()
    if not item:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Tarif introuvable")
    for k, v in data.model_dump().items():
        setattr(item, k, v)
    await db.commit()
    return {"id": str(item.id), "updated": True}


@router.delete("/{pricing_id}")
async def delete_pricing(pricing_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pricing).where(Pricing.id == pricing_id))
    item = result.scalar_one_or_none()
    if not item:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Tarif introuvable")
    await db.delete(item)
    await db.commit()
    return {"deleted": True}
