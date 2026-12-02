import logging
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.core.database import SessionLocal

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

DatabaseStatus = Literal["ok", "unavailable"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    environment: str
    database: DatabaseStatus
    version: str


def probe_database(db: Session) -> DatabaseStatus:
    """Return whether the database answers.

    The exception text is not logged because it can include the database URL.
    """

    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.warning("database health probe failed")
        db.rollback()
        return "unavailable"
    return "ok"


@router.get(
    "/health",
    summary="Service and database status",
    response_model=HealthResponse,
    responses={
        200: {"description": "The API process is up and the database answered."},
        503: {
            "model": HealthResponse,
            "description": "The API process is up and the database did not answer.",
        },
    },
)
def read_health() -> JSONResponse:
    with SessionLocal() as db:
        database = probe_database(db)
    body = HealthResponse(
        status="ok" if database == "ok" else "degraded",
        service="kisan-link-api",
        environment=get_settings().app_env,
        database=database,
        version=__version__,
    )
    return JSONResponse(
        status_code=200 if database == "ok" else 503,
        content=body.model_dump(),
    )
