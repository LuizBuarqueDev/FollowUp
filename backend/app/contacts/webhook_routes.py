import json
import logging
from secrets import compare_digest

import psycopg
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.contacts.cards import INSTANCE_KEY
from app.contacts.ingestion import ingest_group_message
from app.contacts.repository import current_group_for_instance
from app.core.database import connect

router = APIRouter()
logger = logging.getLogger(__name__)
MAX_WEBHOOK_BYTES = 65536


class GroupScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instance: str = Field(pattern=INSTANCE_KEY.pattern, max_length=41)


def has_webhook_token(request: Request) -> bool:
    token = request.app.state.evolution_webhook_token
    values = request.headers.getlist("x-followup-webhook-token")
    return len(values) == 1 and compare_digest(values[0].encode(), token)


@router.post("/internal/v1/webhooks/evolution/scope")
def evolution_scope(request: Request, scope: GroupScope) -> Response:
    if not has_webhook_token(request):
        return Response(status_code=403)
    try:
        with connect() as db:
            group = current_group_for_instance(db, scope.instance)
    except psycopg.Error:
        return Response(status_code=503)
    if group is None:
        return Response(status_code=404)
    return JSONResponse({"group": group}, headers={"Cache-Control": "no-store"})


@router.post("/internal/v1/webhooks/evolution")
async def evolution_webhook(request: Request) -> Response:
    if not has_webhook_token(request):
        return Response(status_code=403)

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_WEBHOOK_BYTES:
            return Response(status_code=413)
        body.extend(chunk)
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        return Response(status_code=400)
    if not isinstance(payload, dict):
        return Response(status_code=400)

    try:
        await run_in_threadpool(ingest_group_message, payload)
    except (psycopg.Error, RuntimeError) as error:
        logger.warning("Processamento de mensagem do grupo indisponível (%s)", type(error).__name__)
        return Response(status_code=503)
    return Response(status_code=204)
