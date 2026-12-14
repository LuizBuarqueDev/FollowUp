from uuid import UUID, uuid4

from app.core.database import connect


class SellerUnavailable(ValueError):
    pass


class SellerNameTaken(ValueError):
    pass


class SellerCreatorUnavailable(ValueError):
    pass


def create_seller(name: str, *, created_by_admin_id: UUID | None = None) -> UUID:
    name = name.strip()
    if not 1 <= len(name) <= 120 or "\x00" in name:
        raise ValueError("Seller name must contain between 1 and 120 characters")

    seller_id = uuid4()
    with connect() as connection:
        if created_by_admin_id is not None:
            creator = connection.execute(
                "SELECT id FROM admins WHERE id = %s AND enabled FOR SHARE", (created_by_admin_id,),
            ).fetchone()
            if creator is None:
                raise SellerCreatorUnavailable("Administrator is no longer active")

        normalized = connection.execute("SELECT seller_name_without_accents(%s)", (name,)).fetchone()[0]
        if not 1 <= len(normalized) <= 120:
            raise ValueError("Seller name must contain between 1 and 120 characters")
        inserted = connection.execute(
            """
            INSERT INTO sellers (id, name, created_by_admin_id) VALUES (%s, %s, %s)
            ON CONFLICT (lower(name)) WHERE status <> 'archived' DO NOTHING
            RETURNING id
            """,
            (seller_id, normalized, created_by_admin_id),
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


