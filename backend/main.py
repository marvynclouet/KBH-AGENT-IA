from contextlib import asynccontextmanager
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import init_db

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup", environment=settings.environment)
    try:
        await init_db()
        log.info("database_initialized")
    except Exception as e:
        log.warning("database_init_failed", error=str(e))
        log.warning("running_without_db")
    yield
    log.info("shutdown")


app = FastAPI(
    title="KBH Agent System",
    description="Système multi-agents IA pour l'agence KBH",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "https://kbh-dashboard.railway.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routers (importés ici au fur et à mesure des phases)
# ---------------------------------------------------------------------------
from routers import health, agents, clients, quotes, invoices, pricing, posts

app.include_router(health.router, tags=["Health"])
app.include_router(agents.router, prefix="/api/agents", tags=["Agents"])
app.include_router(clients.router, prefix="/api/clients", tags=["Clients"])
app.include_router(quotes.router, prefix="/api/quotes", tags=["Devis"])
app.include_router(invoices.router, prefix="/api/invoices", tags=["Factures"])
app.include_router(pricing.router, prefix="/api/pricing", tags=["Tarifs"])
app.include_router(posts.router, prefix="/api/posts", tags=["Posts"])
