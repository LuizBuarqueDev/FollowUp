from asyncio import gather, to_thread
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin.routes import router as admin_router
from app.contacts.webhook_routes import router as evolution_router
from app.core.config import frontend_origin
from app.core.service_settings import initialize_contact_settings
from app.followups.worker import serve_followups
from app.http.health import router as health_router
from app.retention.worker import serve_retention
from app.sellers.routes import router as seller_router
from app.whatsapp.connection_routes import router as connection_router
from app.workers.group_jobs import serve_group_jobs


@asynccontextmanager
async def lifespan(app: FastAPI):
    token = await to_thread(initialize_contact_settings)
    app.state.evolution_webhook_token = token.encode()
    stop = Event()
    workers = (
        Thread(target=serve_group_jobs, args=(stop, token), name="management-groups", daemon=True),
        Thread(target=serve_followups, args=(stop,), name="followups", daemon=True),
        Thread(target=serve_retention, args=(stop,), name="retention", daemon=True),
    )
    for worker in workers:
        worker.start()
    try:
        yield
    finally:
        stop.set()
        await gather(*(to_thread(worker.join, 8) for worker in workers))


app = FastAPI(title="FollowUp", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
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
app.include_router(health_router)
