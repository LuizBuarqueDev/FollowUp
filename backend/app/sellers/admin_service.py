from uuid import UUID

from app.core.database import connect
from app.sellers import repository


class SellerNotFound(RuntimeError):
    pass


class SellerArchived(RuntimeError):
    pass


def list_sellers(status: str, limit: int, offset: int) -> dict:
    selected = ["active", "disabled"] if status == "operational" else [status]
    with connect() as connection:
        items, total = repository.list_page(connection, selected, limit, offset)
    return {"items": items, "total": total}


def change_seller_status(seller_id: UUID, status: str) -> None:
    with connect() as connection:
        current_status = repository.lock_status(connection, seller_id)
        if current_status is None:
            raise SellerNotFound
        if current_status == "archived" and status != "archived":
            raise SellerArchived

        repository.update_status(connection, seller_id, status)
        if status != "active":
            repository.revoke_sessions(connection, seller_id)
            repository.revoke_links(connection, seller_id)
