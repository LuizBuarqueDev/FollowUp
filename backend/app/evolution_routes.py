import json
import logging
from secrets import compare_digest

import psycopg
from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool

from app.config import evolution_webhook_token
from app.contacts import ingest_forwarded_contact

router = APIRouter()
logger = logging.getLogger(__name__)
MAX_WEBHOOK_BYTES = 65536


@router.post("/internal/v1/webhooks/evolution")
async def evolution_webhook(request: Request) -> Response:
    token = evolution_webhook_token()
    if token is None:
        return Response(status_code=404)
    values = request.headers.getlist("x-followup-webhook-token")
    if len(values) != 1 or not compare_digest(values[0].encode(), token.encode()):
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
        await run_in_threadpool(ingest_forwarded_contact, payload)
    except (psycopg.Error, RuntimeError) as error:
        logger.warning("Cadastro de contato indisponível (%s)", type(error).__name__)
        return Response(status_code=503)
    return Response(status_code=204)
