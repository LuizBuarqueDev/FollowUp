from uuid import UUID, uuid4

from app.admin.repository import lock_active_admin
from app.core.database import connect
from app.sellers import repository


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
        if created_by_admin_id is not None and not lock_active_admin(connection, created_by_admin_id):
            raise SellerCreatorUnavailable("Administrator is no longer active")

        normalized = repository.normalize_name(connection, name)
        if not 1 <= len(normalized) <= 120:
            raise ValueError("Seller name must contain between 1 and 120 characters")
        inserted = repository.insert_seller(connection, seller_id, normalized, created_by_admin_id)
        if not inserted:
            raise SellerNameTaken("There is already a seller with this name")
    return seller_id
