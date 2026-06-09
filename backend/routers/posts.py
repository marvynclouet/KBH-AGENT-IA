from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.scheduled_post import ScheduledPost

router = APIRouter()


@router.get("/")
async def list_posts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ScheduledPost).order_by(ScheduledPost.scheduled_at.desc())
    )
    posts = result.scalars().all()
    return [
        {
            "id": str(p.id),
            "platform": p.platform,
            "caption": p.caption,
            "hashtags": p.hashtags,
            "scheduled_at": p.scheduled_at.isoformat() if p.scheduled_at else None,
            "status": p.status,
            "metricool_post_id": p.metricool_post_id,
        }
        for p in posts
    ]
