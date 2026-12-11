import argparse
import hashlib
from uuid import UUID, uuid4

from app.database import connect


class SellerUnavailable(ValueError):
    pass


class SellerNameTaken(ValueError):
    pass


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def create_seller(name: str) -> UUID:
    name = name.strip()
    if not 1 <= len(name) <= 120 or "\x00" in name:
        raise ValueError("Seller name must contain between 1 and 120 characters")

    seller_id = uuid4()
    with connect() as connection:
        normalized = connection.execute("SELECT seller_name_without_accents(%s)", (name,)).fetchone()[0]
        if not 1 <= len(normalized) <= 120:
            raise ValueError("Seller name must contain between 1 and 120 characters")
        inserted = connection.execute(
            """
            INSERT INTO sellers (id, name) VALUES (%s, %s)
            ON CONFLICT (lower(name)) WHERE status <> 'archived' DO NOTHING
            RETURNING id
            """,
            (seller_id, normalized),
        ).fetchone()
        if not inserted:
            raise SellerNameTaken("There is already a seller with this name")
    return seller_id


def revoke_links(connection, seller_id: UUID) -> None:
    connection.execute(
        "UPDATE connection_tokens SET revoked_at = clock_timestamp() "
        "WHERE seller_id = %s AND revoked_at IS NULL AND expires_at > clock_timestamp()",
        (seller_id,),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage FollowUp sellers")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("--name", required=True)
    args = parser.parse_args()

    try:
        print(create_seller(args.name))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
