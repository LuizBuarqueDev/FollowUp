import secrets
from uuid import UUID

from app.core.database import connect
from app.core.security import SESSION_SECONDS, check_login_limit, check_login_total, hash_password, token_hash, verify_password
from app.sellers import repository
from app.sellers.service import SellerUnavailable


def generate_password(seller_id: UUID) -> dict[str, str]:
    with connect() as connection:
        seller = repository.lock_password(connection, seller_id)
        if not seller:
            raise SellerUnavailable("Seller is missing or archived")

        (previous_hash,) = seller
        password = f"{secrets.randbelow(10**8):08d}"
        while previous_hash and verify_password(previous_hash, password):
            password = f"{secrets.randbelow(10**8):08d}"
        repository.update_password(connection, seller_id, hash_password(password))
        repository.revoke_sessions(connection, seller_id)
        repository.revoke_links(connection, seller_id)
        return {"password": password}


def login(name: str, password: str) -> str | None:
    name = name.strip()
    if not name or "\x00" in name:
        return None

    check_login_total("seller")
    with connect() as connection:
        seller = repository.lock_login_record(connection, name)
        check_login_limit("seller", str(seller[0]) if seller else f"unknown:{name.casefold()}")
        if not verify_password(seller[1] if seller else None, password) or not seller or seller[2] != "active":
            return None

        token = secrets.token_urlsafe(32)
        repository.create_session(connection, token_hash(token), seller[0], SESSION_SECONDS)
        return token


def profile(digest: bytes) -> dict[str, str | bool] | None:
    with connect() as connection:
        seller = repository.active_session_profile(connection, digest)
    return {"name": seller[0], "whatsapp_unlinked": seller[1]} if seller else None


def logout(digest: bytes) -> bool:
    with connect() as connection:
        return repository.revoke_session(connection, digest)
