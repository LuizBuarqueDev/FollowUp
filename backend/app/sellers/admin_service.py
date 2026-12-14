from uuid import UUID

from psycopg.rows import dict_row

from app.core.database import connect
from app.sellers.accounts import revoke_sessions
from app.sellers.service import revoke_links


class SellerNotFound(RuntimeError):
    pass


class SellerArchived(RuntimeError):
    pass


def list_sellers(status: str, limit: int, offset: int) -> dict:
    with connect() as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        selected = ("active", "disabled") if status == "operational" else (status,)
        total = connection.execute("SELECT count(*) FROM sellers WHERE status = ANY(%s)", (list(selected),)).fetchone()[0]
        with connection.cursor(row_factory=dict_row) as cursor:
            items = cursor.execute(
                """
                SELECT seller.id, seller.name, (seller.password_hash IS NOT NULL) AS has_password,
                       seller.phone_e164, seller.status, seller.created_at, seller.created_by_admin_id,
                       creator.email AS created_by_admin_email,
                       COALESCE(instance.connection_status, 'idle') AS connection_status
                FROM sellers AS seller LEFT JOIN whatsapp_instances AS instance ON instance.seller_id = seller.id
                LEFT JOIN admins AS creator ON creator.id = seller.created_by_admin_id
                WHERE seller.status = ANY(%s)
                ORDER BY seller.created_at DESC, seller.id DESC
                LIMIT %s OFFSET %s
                """,
                (list(selected), limit, offset),
            ).fetchall()
    return {"items": items, "total": total}


def change_seller_status(seller_id: UUID, status: str) -> None:
    with connect() as connection:
        seller = connection.execute(
            "SELECT status FROM sellers WHERE id = %s FOR UPDATE", (seller_id,),
        ).fetchone()
        if not seller:
            raise SellerNotFound
        if seller[0] == "archived" and status != "archived":
            raise SellerArchived

        connection.execute("UPDATE sellers SET status = %s WHERE id = %s", (status, seller_id))
        if status != "active":
            revoke_sessions(connection, seller_id)
            revoke_links(connection, seller_id)
