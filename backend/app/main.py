import logging
from asyncio import gather, to_thread
from contextlib import asynccontextmanager
from threading import Event, Thread

import psycopg
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from app.admin.routes import router as admin_router
from app.config import frontend_origin
from app.connection_routes import router as connection_router
from app.contact_settings import initialize_contact_settings
from app.evolution_routes import router as evolution_router
from app.followup_worker import serve_followups
from app.group_worker import serve_group_jobs
from app.seller_routes import router as seller_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    token = await to_thread(initialize_contact_settings)
    app.state.evolution_webhook_token = token.encode()
    stop = Event()
    workers = (
        Thread(target=serve_group_jobs, args=(stop, token), name="management-groups", daemon=True),
        Thread(target=serve_followups, args=(stop,), name="followups", daemon=True),
    )
    for worker in workers:
        worker.start()
    try:
        yield
    finally:
        stop.set()
        await gather(*(to_thread(worker.join, 8) for worker in workers))


app = FastAPI(title="FollowUp", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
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
app.include_router(evolution_router)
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
