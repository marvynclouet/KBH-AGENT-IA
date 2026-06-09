"""
Script de seeding de la grille tarifaire initiale.
Usage : python -m migrations.seed_pricing
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from models.pricing import Pricing
from database import Base
from config import settings

INITIAL_PRICING = [
    {"category": "mariage", "service_name": "Seance photo mariage", "unit": "heure", "base_price": 150.00, "description": "Photographe professionnel sur place"},
    {"category": "mariage", "service_name": "Montage video", "unit": "forfait", "base_price": 400.00, "description": "Montage video (prix par minute de rendu)"},
    {"category": "mariage", "service_name": "Reportage photo complet", "unit": "journee", "base_price": 900.00, "description": "Couverture complete de la journee"},
    {"category": "corporate", "service_name": "Seance photo corporate", "unit": "heure", "base_price": 120.00, "description": "Photos professionnelles entreprise"},
    {"category": "corporate", "service_name": "Video institutionnelle", "unit": "forfait", "base_price": 1500.00, "description": "Video de presentation entreprise"},
    {"category": "ads", "service_name": "Tournage publicite", "unit": "journee", "base_price": 800.00, "description": "Tournage et realisation spot publicitaire"},
    {"category": "ads", "service_name": "Motion design / animation", "unit": "heure", "base_price": 90.00, "description": "Animation et effets visuels"},
    {"category": "community_management", "service_name": "Gestion reseaux sociaux", "unit": "forfait", "base_price": 500.00, "description": "Gestion mensuelle d'un compte (3 posts/semaine)"},
]


async def seed():
    engine = create_async_engine(settings.database_url, echo=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        for item in INITIAL_PRICING:
            session.add(Pricing(**item))
        await session.commit()
    print(f"Seeded {len(INITIAL_PRICING)} pricing items.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
