import logging
import re

import psycopg
from fastapi import APIRouter, HTTPException, Request, Response
from redis.exceptions import RedisError

from app.connection import AccessError, connection_status
from app.connection_cache import RATE_WINDOW_SECONDS
from app.evolution import EvolutionUnavailable

router = APIRouter()
logger = logging.getLogger(__name__)
authorization = re.compile(r"Bearer ([A-Za-z0-9_-]{43})", re.IGNORECASE | re.ASCII)


@router.api_route("/v1/connection", methods=["GET", "POST"])
def connect(request: Request, response: Response) -> dict:
    headers = {"Cache-Control": "no-store"}
    credentials = request.headers.getlist("authorization")
    match = authorization.fullmatch(credentials[0]) if len(credentials) == 1 else None
    if not match:
        raise HTTPException(401, "Invalid connection link", headers={**headers, "WWW-Authenticate": "Bearer"})

    try:
        result = connection_status(match[1], start=request.method == "POST")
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
