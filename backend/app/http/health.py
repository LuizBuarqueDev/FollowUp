import logging

import psycopg
from fastapi import APIRouter, HTTPException, Response


router = APIRouter()
logger = logging.getLogger(__name__)


@router.api_route("/health", methods=["GET", "HEAD"])
def liveness(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}


@router.get("/internal/health")
def health() -> dict[str, str]:
    try:
        with psycopg.connect(
            connect_timeout=2,
            options="-c statement_timeout=2000",
        ) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        logger.warning("PostgreSQL health check failed (%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from error

    return {"status": "ok"}
