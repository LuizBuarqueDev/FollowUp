import logging

import psycopg
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from app.admin.routes import router as admin_router
from app.config import frontend_origin
from app.connection_routes import router as connection_router
from app.seller_routes import router as seller_router

app = FastAPI(title="FollowUp", docs_url=None, redoc_url=None, openapi_url=None)
logger = logging.getLogger(__name__)

origin = frontend_origin()
if origin:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization"],
    )
app.include_router(connection_router)
app.include_router(admin_router)
app.include_router(seller_router)


@app.api_route("/health", methods=["GET", "HEAD"])
def liveness(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}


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
