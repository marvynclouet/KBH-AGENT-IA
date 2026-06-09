from fastapi import APIRouter
from datetime import datetime

router = APIRouter()


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "KBH Agent System",
        "version": "1.0.0",
    }


@router.get("/")
async def root():
    return {"message": "KBH Agent System API", "docs": "/docs"}
