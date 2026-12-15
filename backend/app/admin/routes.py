from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, SecretStr

from app.admin import auth
from app.http.frontend import FrontendRoute
from app.sellers import admin_service
from app.sellers.accounts import generate_password
from app.sellers.service import SellerCreatorUnavailable, SellerNameTaken, SellerUnavailable, create_seller

router = APIRouter(prefix="/v1/admin", route_class=FrontendRoute)


class LoginBody(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=auth.PASSWORD_MAX_LENGTH)


class CreateSellerBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class SellerStatusBody(BaseModel):
    status: Literal["active", "disabled"]


def require_admin(request: Request) -> auth.AdminSession:
    admin = auth.identify_admin(request.headers.getlist("authorization"))
    if not admin:
        raise HTTPException(401, "Invalid administrative session")
    return admin


Admin = Annotated[auth.AdminSession, Depends(require_admin)]


@router.post("/session")
def login(body: LoginBody) -> dict:
    token = auth.login(body.email, body.password.get_secret_value())
    if not token:
        raise HTTPException(401, "Invalid credentials")
    return {"session_token": token, "max_age": auth.SESSION_SECONDS}


@router.delete("/session", status_code=204)
def logout(admin: Admin) -> Response:
    auth.revoke_session(admin.digest)
    return Response(status_code=204)


@router.get("/sellers")
def list_sellers(
    admin: Admin,
    status: Literal["operational", "active", "disabled", "archived"] = "operational",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
) -> dict:
    return {"admin_email": admin.email, **admin_service.list_sellers(status, limit, offset)}


@router.post("/sellers", status_code=201)
def add_seller(body: CreateSellerBody, admin: Admin) -> dict:
    try:
        seller_id = create_seller(body.name, created_by_admin_id=admin.id)
    except SellerCreatorUnavailable:
        raise HTTPException(401, "Invalid administrative session") from None
    except SellerNameTaken:
        raise HTTPException(409, "Seller name already in use") from None
    except ValueError:
        raise HTTPException(422, "Invalid seller name") from None
    return {"id": seller_id}


def update_status(seller_id: UUID, status: str) -> Response:
    try:
        admin_service.change_seller_status(seller_id, status)
    except admin_service.SellerNotFound:
        raise HTTPException(404, "Seller not found") from None
    except admin_service.SellerArchived:
        raise HTTPException(409, "Seller is archived") from None
    return Response(status_code=204)


@router.patch("/sellers/{seller_id}", status_code=204)
def change_status(seller_id: UUID, body: SellerStatusBody, _admin: Admin) -> Response:
    return update_status(seller_id, body.status)


@router.delete("/sellers/{seller_id}", status_code=204)
def archive_seller(seller_id: UUID, _admin: Admin) -> Response:
    return update_status(seller_id, "archived")


@router.post("/sellers/{seller_id}/password")
def generate_seller_password(seller_id: UUID, _admin: Admin) -> dict:
    try:
        return generate_password(seller_id)
    except SellerUnavailable:
        raise HTTPException(409, "Seller is missing or archived") from None
