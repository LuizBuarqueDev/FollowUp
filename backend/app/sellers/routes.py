from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr

from app.core.security import PASSWORD_MAX_LENGTH, SESSION_SECONDS, bearer_digest
from app.http.frontend import FrontendRoute
from app.sellers import accounts
from app.whatsapp.connection import AccessError, allow_relink, unlink_whatsapp
from app.whatsapp.connection_routes import connection_response

router = APIRouter(prefix="/v1/seller", route_class=FrontendRoute)


class LoginBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    password: SecretStr = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


def require_digest(request: Request) -> bytes:
    digest = bearer_digest(request.headers.getlist("authorization"))
    if not digest:
        raise HTTPException(401, "Invalid seller session")
    return digest


SellerDigest = Annotated[bytes, Depends(require_digest)]


@router.post("/session")
def login(body: LoginBody) -> dict:
    token = accounts.login(body.name, body.password.get_secret_value())
    if not token:
        raise HTTPException(401, "Invalid credentials")
    return {"session_token": token, "max_age": SESSION_SECONDS}


@router.get("/session")
def profile(digest: SellerDigest) -> dict:
    result = accounts.profile(digest)
    if not result:
        raise HTTPException(401, "Invalid seller session")
    return result


@router.delete("/session", status_code=204)
def logout(digest: SellerDigest) -> Response:
    if not accounts.logout(digest):
        raise HTTPException(401, "Invalid seller session")
    return Response(status_code=204)


@router.api_route("/connection", methods=["GET", "POST"])
def connect(request: Request, response: Response) -> dict:
    return connection_response(request, response, session=True)


@router.delete("/connection", status_code=204)
def unlink(digest: SellerDigest) -> Response:
    try:
        unlink_whatsapp(digest)
    except AccessError as error:
        raise HTTPException(error.status, str(error)) from None
    return Response(status_code=204)


@router.patch("/connection", status_code=204)
def relink(digest: SellerDigest) -> Response:
    try:
        allow_relink(digest)
    except AccessError as error:
        raise HTTPException(error.status, str(error)) from None
    return Response(status_code=204)
