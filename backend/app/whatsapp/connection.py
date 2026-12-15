from uuid import UUID

import psycopg

from app.core.database import connect, notify_work
from app.sellers import repository as sellers
from app.whatsapp import connection_repository as repository
from app.whatsapp import evolution, group_repository, qr_cache


class AccessError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def check_credential(connection: psycopg.Connection, digest: bytes, seller_id: UUID, *, session: bool) -> None:
    if repository.credential_owner(connection, digest, session=session) != seller_id:
        raise AccessError(401, "Invalid connection credential")


def lock_seller(connection: psycopg.Connection, digest: bytes, *, session: bool) -> tuple[UUID, str | None]:
    seller_id = repository.credential_owner(connection, digest, session=session)
    if not seller_id:
        raise AccessError(401, "Invalid connection credential")
    seller = sellers.lock_status_and_phone(connection, seller_id)
    check_credential(connection, digest, seller_id, session=session)
    if not seller or seller[0] != "active":
        raise AccessError(403, "Seller access disabled")
    return seller_id, seller[1]


def bind_phone(connection: psycopg.Connection, seller_id: UUID, current: str | None, phone: str) -> bool:
    if current:
        return current == phone
    return sellers.try_bind_phone(connection, seller_id, phone)


def observe_instance(
    connection: psycopg.Connection, seller_id: UUID, current_phone: str | None,
    key: str, previous_status: str, *, start: bool,
) -> tuple[str, dict[str, str] | None]:
    provider_state = evolution.instance_state(key)
    if provider_state == "open":
        qr_cache.clear_qr(key)
        phone = evolution.owner_phone(key)
        if not phone:
            return "awaiting_scan", None
        status = "connected" if bind_phone(connection, seller_id, current_phone, phone) else "error"
        return status, None

    if provider_state == "connecting":
        qr = qr_cache.current_qr(key)
        if qr or not start:
            return "awaiting_scan", qr
    else:
        qr_cache.clear_qr(key)
        if not start:
            return ("idle" if previous_status == "idle" else "disconnected"), None

    if provider_state is None:
        evolution.create_instance(key)
    image = evolution.start_connection(key)
    qr = qr_cache.remember_qr(key, image) if image else None
    return "awaiting_scan", qr


def synchronize(
    connection: psycopg.Connection, seller_id: UUID, current_phone: str | None, *, start: bool,
) -> dict:
    instance = repository.find_instance(connection, seller_id)
    if not instance:
        return {"status": "idle", "qr_code": None}

    instance_id, key, previous_status, pairing_pending = instance
    status, qr = observe_instance(connection, seller_id, current_phone, key, previous_status, start=start)
    qr_confirmed = status == "connected" and pairing_pending
    pairing_pending = status == "awaiting_scan" and (pairing_pending or qr is not None)
    paired_at = repository.record_observation(connection, instance_id, status, pairing_pending, qr_confirmed)
    if qr_confirmed:
        group_repository.ensure_after_pairing(connection, seller_id, instance_id, paired_at)
        notify_work(connection)
    return {"status": status, "qr_code": qr}


def connection_status(digest: bytes, *, start: bool, session: bool) -> dict:
    with connect() as connection:
        seller_id, current_phone = lock_seller(connection, digest, session=session)
        if repository.is_unlinked(connection, seller_id):
            return {"status": "idle", "qr_code": None}
        if not qr_cache.limit_requests(seller_id):
            raise AccessError(429, "Connection rate limit exceeded")
        if not start:
            result = synchronize(connection, seller_id, current_phone, start=False)
            check_credential(connection, digest, seller_id, session=session)
            return result

        repository.reserve_instance(connection, seller_id)

    # Keep the reservation across provider timeouts, then serialize QR generation for this seller.
    with connect() as connection:
        seller_id, current_phone = lock_seller(connection, digest, session=session)
        if repository.is_unlinked(connection, seller_id):
            return {"status": "idle", "qr_code": None}
        result = synchronize(connection, seller_id, current_phone, start=True)
        check_credential(connection, digest, seller_id, session=session)
        return result


def unlink_whatsapp(digest: bytes) -> None:
    with connect() as connection:
        seller_id, _ = lock_seller(connection, digest, session=True)
        repository.request_unlink(connection, seller_id)
        sellers.revoke_links(connection, seller_id)


def allow_relink(digest: bytes) -> None:
    with connect() as connection:
        seller_id, _ = lock_seller(connection, digest, session=True)
        if not repository.allow_relink(connection, seller_id):
            raise AccessError(409, "Previous WhatsApp connection is still being removed")
