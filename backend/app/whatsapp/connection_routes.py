import logging

import psycopg
from fastapi import APIRouter, HTTPException, Request, Response
from redis.exceptions import RedisError

from app.core.security import bearer_digest
from app.whatsapp.connection import AccessError, connection_status
from app.whatsapp.evolution import EvolutionUnavailable
from app.whatsapp.qr_cache import RATE_WINDOW_SECONDS

router = APIRouter()
logger = logging.getLogger(__name__)


@router.api_route("/v1/connection", methods=["GET", "POST"])
def connect(request: Request, response: Response) -> dict:
    return connection_response(request, response, session=False)


def connection_response(request: Request, response: Response, *, session: bool) -> dict:
    headers = {"Cache-Control": "no-store"}
    digest = bearer_digest(request.headers.getlist("authorization"))
    if not digest:
        raise HTTPException(401, "Invalid connection credential", headers={**headers, "WWW-Authenticate": "Bearer"})

    try:
        result = connection_status(digest, start=request.method == "POST", session=session)
    except AccessError as error:
        if error.status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        if error.status == 429:
            headers["Retry-After"] = str(RATE_WINDOW_SECONDS)
        raise HTTPException(error.status, str(error), headers=headers) from None
    except (psycopg.Error, RedisError, EvolutionUnavailable) as error:
        logger.warning("WhatsApp connection unavailable (%s)", type(error).__name__)
        raise HTTPException(503, "Connection unavailable", headers=headers) from None

    response.headers.update(headers)
    return result
