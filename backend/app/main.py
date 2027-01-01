import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel.ext.asyncio.session import AsyncSession

from .admin import setup_admin
from .api.router import api_router
from .core.config import settings
from .db.session import engine
from .services.march import finish_due_marches
from .services.production import finish_due_constructions

logger = logging.getLogger(__name__)


async def _catch_up_forever() -> None:
    while True:
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await finish_due_constructions(session)
                await finish_due_marches(session)
        except Exception:  # e.g. the database is busy; the loop must go on
            logger.exception("Could not finish constructions or marches")
        await asyncio.sleep(1)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    task = asyncio.create_task(_catch_up_forever())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    setup_admin(app, engine)
    return app


app = create_app()
