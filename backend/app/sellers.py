import argparse
import hashlib
import secrets
from urllib.parse import urlencode
from uuid import UUID, uuid4

from app.config import frontend_origin
from app.database import connect


class SellerUnavailable(ValueError):
    pass


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def create_seller(name: str) -> UUID:
    name = name.strip()
    if not 1 <= len(name) <= 120:
        raise ValueError("Seller name must contain between 1 and 120 characters")

    seller_id = uuid4()
    with connect() as connection:
        connection.execute("INSERT INTO sellers (id, name) VALUES (%s, %s)", (seller_id, name))
    return seller_id


def revoke_links(connection, seller_id: UUID) -> None:
    connection.execute(
        "UPDATE connection_tokens SET revoked_at = clock_timestamp() "
        "WHERE seller_id = %s AND revoked_at IS NULL AND expires_at > clock_timestamp()",
        (seller_id,),
    )


def issue_link(seller_id: UUID, ttl_minutes: int) -> str:
    with connect() as connection:
        seller = connection.execute(
            "SELECT status FROM sellers WHERE id = %s FOR UPDATE", (seller_id,)
        ).fetchone()
        if not seller or seller[0] != "active":
            raise SellerUnavailable("Seller is missing or inactive")

        return issue_locked_link(connection, seller_id, ttl_minutes)


def issue_locked_link(connection, seller_id: UUID, ttl_minutes: int) -> str:
    if not 1 <= ttl_minutes <= 1440:
        raise ValueError("Link lifetime must be between 1 and 1440 minutes")
    origin = frontend_origin()
    if not origin:
        raise ValueError("Set FOLLOWUP_FRONTEND_ORIGIN before issuing links")

    token = secrets.token_urlsafe(32)
    revoke_links(connection, seller_id)
    connection.execute(
        "INSERT INTO connection_tokens (token_hash, seller_id, expires_at) "
        "VALUES (%s, %s, clock_timestamp() + make_interval(mins => %s))",
        (token_hash(token), seller_id, ttl_minutes),
    )

    return f"{origin}/#{urlencode({'token': token})}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage FollowUp seller connection links")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("--name", required=True)
    issue = commands.add_parser("issue-link")
    issue.add_argument("seller_id", type=UUID)
    issue.add_argument("--ttl-minutes", type=int, default=30)
    args = parser.parse_args()

    try:
        if args.command == "create":
            print(create_seller(args.name))
        else:
            print(issue_link(args.seller_id, args.ttl_minutes))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
