import re
import secrets
from uuid import UUID

from app.database import connect
from app.passwords import SESSION_SECONDS, check_login_limit, hash_password, verify_password
from app.sellers import SellerUnavailable, revoke_links, token_hash

username_pattern = re.compile(r"vendedor-[1-9][0-9]{0,18}")


def revoke_sessions(connection, seller_id: UUID) -> None:
    connection.execute("DELETE FROM seller_sessions WHERE seller_id = %s", (seller_id,))


def generate_password(seller_id: UUID) -> dict[str, str]:
    with connect() as connection:
        seller = connection.execute(
            "SELECT username, password_hash FROM sellers WHERE id = %s AND status <> 'archived' FOR UPDATE",
            (seller_id,),
        ).fetchone()
        if not seller:
            raise SellerUnavailable("Seller is missing or archived")

        username, previous_hash = seller
        password = f"{secrets.randbelow(10**8):08d}"
        while previous_hash and verify_password(previous_hash, password):
            password = f"{secrets.randbelow(10**8):08d}"
        connection.execute(
            "UPDATE sellers SET password_hash = %s WHERE id = %s",
            (hash_password(password), seller_id),
        )
        revoke_sessions(connection, seller_id)
        revoke_links(connection, seller_id)
        return {"username": username, "password": password}


def login(username: str, password: str) -> str | None:
    username = username.strip().lower()
    if not username_pattern.fullmatch(username):
        return None

    check_login_limit("seller", username)
    with connect() as connection:
        seller = connection.execute(
            "SELECT id, password_hash, status FROM sellers WHERE username = %s FOR UPDATE", (username,)
        ).fetchone()
        if not verify_password(seller[1] if seller else None, password) or not seller or seller[2] != "active":
            return None

        token = secrets.token_urlsafe(32)
        connection.execute("DELETE FROM seller_sessions WHERE expires_at <= clock_timestamp()")
        connection.execute(
            "INSERT INTO seller_sessions (token_hash, seller_id, expires_at) "
            "VALUES (%s, %s, clock_timestamp() + make_interval(secs => %s))",
            (token_hash(token), seller[0], SESSION_SECONDS),
        )
        return token


def profile(digest: bytes) -> dict[str, str] | None:
    with connect() as connection:
        seller = connection.execute(
            """
            SELECT seller.name, seller.username
            FROM seller_sessions AS session JOIN sellers AS seller ON seller.id = session.seller_id
            WHERE session.token_hash = %s AND session.expires_at > clock_timestamp()
                AND seller.status = 'active'
            """,
            (digest,),
        ).fetchone()
    return {"name": seller[0], "username": seller[1]} if seller else None


def logout(digest: bytes) -> bool:
    with connect() as connection:
        return connection.execute(
            "DELETE FROM seller_sessions WHERE token_hash = %s AND expires_at > clock_timestamp() RETURNING 1",
            (digest,),
        ).fetchone() is not None
