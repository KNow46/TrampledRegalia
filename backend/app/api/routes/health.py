from fastapi import APIRouter, Depends
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.db.session import get_session

router = APIRouter(tags=["health"])


@router.get("/", summary="Project metadata")
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/health", summary="API health check")
async def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/db", summary="Database health check")
async def database_healthcheck(session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    result = await session.exec(select(1))
    result.one()
    return {"database": "ok"}
