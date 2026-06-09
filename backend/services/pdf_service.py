"""
Service PDF — génération devis et factures aux couleurs KBH.
Utilise Jinja2 pour le rendu HTML et WeasyPrint pour la conversion PDF.
"""
import asyncio
import ctypes
import io
import os
from datetime import datetime
from pathlib import Path

# macOS/Homebrew: patch ctypes.util.find_library so cffi can locate pango/cairo
# libs installed in /opt/homebrew/lib without requiring DYLD_LIBRARY_PATH.
import ctypes.util as _ctypes_util
import sys as _sys

if _sys.platform == "darwin" and os.path.isdir("/opt/homebrew/lib"):
    _brew = "/opt/homebrew/lib"
    _orig_find_library = _ctypes_util.find_library

    def _brew_find_library(name: str):
        result = _orig_find_library(name)
        if result is not None:
            return result
        # Try common Homebrew dylib naming patterns
        for candidate in (
            f"{_brew}/lib{name}.dylib",
            f"{_brew}/{name}.dylib",
            f"{_brew}/lib{name}.0.dylib",
        ):
            if os.path.exists(candidate):
                return candidate
        return None

    _ctypes_util.find_library = _brew_find_library

    # Also preload with RTLD_GLOBAL as a secondary safety net
    for _fname in (
        "libgobject-2.0.0.dylib", "libpango-1.0.0.dylib",
        "libharfbuzz.0.dylib", "libharfbuzz-subset.0.dylib",
        "libfontconfig.1.dylib", "libpangoft2-1.0.0.dylib",
        "libcairo.2.dylib", "libpangocairo-1.0.0.dylib",
    ):
        _path = f"{_brew}/{_fname}"
        if os.path.exists(_path):
            ctypes.CDLL(_path, ctypes.RTLD_GLOBAL)

from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

from config import settings

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=True,
)

MOIS_FR = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


def _base_context() -> dict:
    now = datetime.utcnow()
    return {
        "date": now.strftime("%d/%m/%Y"),
        "kbh_primary_color": settings.kbh_primary_color,
        "kbh_siret": settings.kbh_siret,
        "kbh_address": settings.kbh_address,
        "kbh_email": settings.kbh_email,
        "kbh_phone": settings.kbh_phone,
    }


def _render_pdf(template_name: str, context: dict) -> bytes:
    template = _jinja_env.get_template(template_name)
    html_content = template.render(**context)
    pdf_io = io.BytesIO()
    HTML(string=html_content).write_pdf(pdf_io)
    return pdf_io.getvalue()


def _client_context(data: dict) -> dict:
    """Extrait les infos client d'un dict devis/facture pour le template."""
    info = data.get("client_info") or {}
    return {
        "client_name": info.get("name") or data.get("client_name") or "Client",
        "client_email": info.get("email") or data.get("client_email") or "",
        "client_phone": info.get("phone") or data.get("client_phone") or "",
        "client_company": info.get("company") or data.get("client_company") or "",
        "client_address": info.get("address") or data.get("client_address") or "",
        "client_type": data.get("client_type", ""),
    }


async def generate_devis_pdf(quote_number: str, devis_data: dict) -> bytes:
    context = _base_context()
    context.update(_client_context(devis_data))
    context.update(
        {
            "quote_number": quote_number,
            "items": devis_data.get("items", []),
            "total_ht": devis_data.get("total_ht", 0),
            "tva_rate": devis_data.get("tva_rate", 20),
            "tva": devis_data.get("tva", 0),
            "total_ttc": devis_data.get("total_ttc", 0),
            "delivery_delay": devis_data.get("delivery_delay"),
            "notes": devis_data.get("notes"),
            "valid_until": _valid_until_date(),
        }
    )
    return await asyncio.to_thread(_render_pdf, "devis.html", context)


async def generate_facture_pdf(invoice_number: str, invoice_data: dict) -> bytes:
    context = _base_context()
    context.update(_client_context(invoice_data))
    context.update(
        {
            "invoice_number": invoice_number,
            "quote_number": invoice_data.get("quote_number", ""),
            "items": invoice_data.get("items", []),
            "total_ht": invoice_data.get("total_ht", 0),
            "tva_rate": invoice_data.get("tva_rate", 20),
            "tva": invoice_data.get("tva", 0),
            "total_ttc": invoice_data.get("total_ttc", 0),
            "due_date": invoice_data.get("due_date", ""),
            "notes": invoice_data.get("notes"),
        }
    )
    return await asyncio.to_thread(_render_pdf, "facture.html", context)


def _valid_until_date() -> str:
    from datetime import timedelta
    d = datetime.utcnow() + timedelta(days=30)
    return d.strftime("%d/%m/%Y")
