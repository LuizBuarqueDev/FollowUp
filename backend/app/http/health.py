import logging

import psycopg
from fastapi import APIRouter, HTTPException, Response

from app.core.database import check_available


router = APIRouter()
logger = logging.getLogger(__name__)


@router.api_route("/health", methods=["GET", "HEAD"])
def liveness(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}


@router.get("/internal/health")
def health() -> dict[str, str]:
    try:
        check_available()
    except psycopg.Error as error:
        logger.warning("PostgreSQL health check failed (%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from error

    return {"status": "ok"}
