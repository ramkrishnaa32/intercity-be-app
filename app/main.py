from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api import api_router
from app.config import get_settings
from app.db import get_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Hook for startup/shutdown work (warm caches, etc.). Kept minimal for MVP.
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="InterCity API",
        version="0.1.0",
        description="Shared travel platform — MVP backend.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {"app": settings.app_name, "env": settings.app_env, "status": "ok"}

    @app.get("/health", tags=["meta"])
    def health(db: Session = Depends(get_db)) -> dict[str, Any]:
        """Liveness + DB + PostGIS check."""
        db_ok = False
        postgis_version: str | None = None
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
            row = db.execute(text("SELECT PostGIS_Full_Version()")).scalar()
            postgis_version = str(row) if row else None
        except SQLAlchemyError:
            db_ok = False

        return {
            "status": "ok" if db_ok else "degraded",
            "db": db_ok,
            "postgis": postgis_version,
        }

    app.include_router(api_router)
    return app


app = create_app()
