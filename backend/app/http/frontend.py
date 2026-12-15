import logging
import os
from secrets import compare_digest

import psycopg
from fastapi import HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from redis.exceptions import RedisError

from app.core.security import PasswordBusy

logger = logging.getLogger(__name__)
private_headers = {"Cache-Control": "no-store"}


class FrontendRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            key = os.getenv("FOLLOWUP_ADMIN_API_KEY", "")
            credentials = request.headers.getlist("x-followup-admin-key")
            if len(key) < 32 or len(credentials) != 1 or not compare_digest(credentials[0].encode(), key.encode()):
                return JSONResponse({"detail": "Forbidden"}, status_code=403, headers=private_headers)

            try:
                response = await handle(request)
            except RequestValidationError:
                return JSONResponse({"detail": "Invalid request"}, status_code=422, headers=private_headers)
            except PasswordBusy:
                return JSONResponse(
                    {"detail": "Try again later"},
                    status_code=429,
                    headers={**private_headers, "Retry-After": "60"},
                )
            except (psycopg.Error, RedisError) as error:
                logger.warning("Account operation unavailable (%s)", type(error).__name__)
                return JSONResponse({"detail": "Account operation unavailable"}, status_code=503, headers=private_headers)
            except HTTPException as error:
                return JSONResponse(
                    {"detail": error.detail},
                    status_code=error.status_code,
                    headers={**private_headers, **(error.headers or {})},
                )

            response.headers.update(private_headers)
            return response

        return guarded
