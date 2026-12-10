from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, SecretStr

from app.admin import auth, seller_management
from app.config import frontend_origin
from app.frontend_routes import FrontendRoute
from app.seller_accounts import generate_password
from app.sellers import SellerUnavailable, create_seller, issue_link

router = APIRouter(prefix="/v1/admin", route_class=FrontendRoute)


class LoginBody(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=auth.PASSWORD_MAX_LENGTH)


class CreateSellerBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class SellerStatusBody(BaseModel):
    status: Literal["active", "disabled"]


class ConnectionLinkBody(BaseModel):
    ttl_minutes: int = Field(default=30, ge=1, le=1440)


def require_admin(request: Request) -> tuple[bytes, UUID, str]:
    admin = auth.identify_admin(request.headers.getlist("authorization"))
    if not admin:
        raise HTTPException(401, "Invalid administrative session")
    return admin


Admin = Annotated[tuple[bytes, UUID, str], Depends(require_admin)]


@router.post("/session")
def login(body: LoginBody) -> dict:
    token = auth.login(body.email, body.password.get_secret_value())
    if not token:
        raise HTTPException(401, "Invalid credentials")
    return {"session_token": token, "max_age": auth.SESSION_SECONDS}


@router.delete("/session", status_code=204)
def logout(admin: Admin) -> Response:
    auth.revoke_session(admin[0])
    return Response(status_code=204)


@router.get("/sellers")
def list_sellers(
    admin: Admin,
    status: Literal["operational", "active", "disabled", "archived"] = "operational",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
) -> dict:
    return {"admin_email": admin[2], **seller_management.list_sellers(status, limit, offset)}


@router.post("/sellers", status_code=201)
def add_seller(body: CreateSellerBody, _admin: Admin) -> dict:
    try:
        seller_id = create_seller(body.name)
    except ValueError:
        raise HTTPException(422, "Invalid seller name") from None
    return {"id": seller_id}


def update_status(seller_id: UUID, status: str) -> Response:
    try:
        seller_management.change_seller_status(seller_id, status)
    except seller_management.SellerNotFound:
        raise HTTPException(404, "Seller not found") from None
    except seller_management.SellerArchived:
        raise HTTPException(409, "Seller is archived") from None
    return Response(status_code=204)


@router.patch("/sellers/{seller_id}", status_code=204)
def change_status(seller_id: UUID, body: SellerStatusBody, _admin: Admin) -> Response:
    return update_status(seller_id, body.status)


@router.delete("/sellers/{seller_id}", status_code=204)
def archive_seller(seller_id: UUID, _admin: Admin) -> Response:
    return update_status(seller_id, "archived")


@router.post("/sellers/{seller_id}/connection-link")
def create_link(seller_id: UUID, body: ConnectionLinkBody, _admin: Admin) -> dict:
    if not frontend_origin():
        raise HTTPException(503, "Frontend origin is missing")
    try:
        link = issue_link(seller_id, body.ttl_minutes)
    except SellerUnavailable:
        raise HTTPException(409, "Seller is missing or inactive") from None
    return {"url": link}


@router.post("/sellers/{seller_id}/password")
def generate_seller_password(seller_id: UUID, _admin: Admin) -> dict:
    try:
        return generate_password(seller_id)
    except SellerUnavailable:
        raise HTTPException(409, "Seller is missing or archived") from None
