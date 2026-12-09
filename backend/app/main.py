import logging

import psycopg
from fastapi import FastAPI, HTTPException

app = FastAPI(title="FollowUp", docs_url=None, redoc_url=None, openapi_url=None)
logger = logging.getLogger(__name__)


@app.get("/internal/health")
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
