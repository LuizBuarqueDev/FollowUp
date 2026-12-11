import argparse
import logging
from uuid import UUID

import psycopg

from app import evolution
from app.database import connect

BATCH_SIZE = 10
WORKER_LOCK = (67745, 4)
GROUP_DESCRIPTION = (
    "Encaminhe aqui o cartão de contato de cada cliente que deseja acompanhar."
)
logger = logging.getLogger(__name__)


class GroupReplacementUnavailable(RuntimeError):
    pass


def confirmed_owner(instance_key: str, phone: str) -> bool:
    return evolution.instance_state(instance_key) == "open" and evolution.owner_phone(instance_key) == phone


def replacement_target(db, seller_id: UUID, *, lock: bool = False):
    query = """
        SELECT group_link.id, group_link.instance_id, group_link.provider_group_id,
               seller.phone_e164, instance.provider_instance_key
        FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE seller.id = %s AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected' AND group_link.archived_at IS NULL
            AND group_link.state IN ('linked', 'complete', 'review_welcome')
    """
    if lock:
        query += " FOR UPDATE OF seller, group_link"
    return db.execute(query, (seller_id,)).fetchone()


def replace_missing_group(db, seller_id: UUID) -> bool:
    target = replacement_target(db, seller_id)
    if not target:
        raise GroupReplacementUnavailable("Nenhum grupo vinculado elegível para substituição.")

    group_link_id, instance_id, group_id, phone, instance_key = target
    try:
        connected = confirmed_owner(instance_key, phone)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao confirmar o titular no Evolution ({error}).") from None
    if not connected:
        raise GroupReplacementUnavailable("O Evolution não confirmou a conexão do titular.")

    try:
        participating = evolution.participates_in_group(instance_key, group_id)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao consultar a lista de grupos no Evolution ({error}).") from None
    if participating:
        print("O vendedor ainda participa do grupo vinculado. O vínculo foi mantido.")
        return False

    # A consulta ao Evolution pode demorar. Confirme o vínculo sob bloqueio antes de alterá-lo.
    with db.transaction():
        if replacement_target(db, seller_id, lock=True) != target:
            raise GroupReplacementUnavailable("O cadastro mudou durante a consulta. O vínculo foi mantido.")
        db.execute("UPDATE management_groups SET archived_at = now() WHERE id = %s", (group_link_id,))
        db.execute("INSERT INTO management_groups (seller_id, instance_id) VALUES (%s, %s)", (seller_id, instance_id))
    return True


def defer(db, group_link_id: UUID, state: str) -> None:
    db.execute(
        """
        UPDATE management_groups SET state = %s, next_attempt_at = now() + interval '1 minute'
        WHERE id = %s
        """,
        (state, group_link_id),
    )


def advance(db, group_link_id: UUID, state: str) -> bool:
    creating = state == "pending"
    in_flight = "creating" if creating else "sending"
    review = "review_create" if creating else "review_welcome"

    # Commit the intention before issuing any request that changes WhatsApp.
    reserved = db.execute(
        "UPDATE management_groups SET state = %s WHERE id = %s AND archived_at IS NULL AND state = %s RETURNING id",
        (in_flight, group_link_id, state),
    ).fetchone()
    if not reserved:
        return False

    with db.transaction():
        target = db.execute(
            """
            SELECT seller.name, seller.phone_e164, instance.provider_instance_key, group_link.provider_group_id
            FROM management_groups AS group_link
            JOIN sellers AS seller ON seller.id = group_link.seller_id
            JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
            WHERE group_link.id = %s AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                AND instance.connection_status = 'connected'
            FOR UPDATE OF seller
            """,
            (group_link_id,),
        ).fetchone()
        if not target:
            defer(db, group_link_id, state)
            return False
        name, phone, instance_key, group_id = target

        try:
            connected = confirmed_owner(instance_key, phone)
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            defer(db, group_link_id, state)
            return False

        try:
            if creating:
                group_id = evolution.create_management_group(
                    instance_key, f"Gerenciador de Clientes — {name}", GROUP_DESCRIPTION, phone,
                )
                db.execute(
                    "UPDATE management_groups SET provider_group_id = %s, state = 'linked' WHERE id = %s",
                    (group_id, group_link_id),
                )
            else:
                days = db.execute("SELECT default_followup_days FROM global_settings WHERE singleton").fetchone()[0]
                text = (
                    "Olá! Este grupo será usado para gerenciar seus acompanhamentos.\n\n"
                    "Para cadastrar um cliente, encaminhe o cartão de contato dele para este grupo.\n\n"
                    f"O prazo padrão de acompanhamento é de {days} dias."
                )
                message_id = evolution.send_group_text(instance_key, group_id, text)
                db.execute(
                    "UPDATE management_groups SET welcome_message_id = %s, state = 'complete' WHERE id = %s",
                    (message_id, group_link_id),
                )
        except evolution.EvolutionUnavailable:
            db.execute("UPDATE management_groups SET state = %s WHERE id = %s", (review, group_link_id))
            logger.warning("Management group requires review (%s)", review)
            return False
    return True


def run(seller_id: UUID | None = None, *, replace_missing: bool = False) -> None:
    if replace_missing and seller_id is None:
        raise GroupReplacementUnavailable("A substituição exige o UUID de um vendedor.")

    with connect() as db:
        db.autocommit = True
        # A new worker can inspect interrupted intents only after the old session releases this lock.
        if not db.execute("SELECT pg_try_advisory_lock(%s, %s)", WORKER_LOCK).fetchone()[0]:
            if seller_id is not None:
                print("Outra execução está processando grupos.")
            return

        scope = (seller_id, seller_id)
        interrupted = db.execute(
            """
            UPDATE management_groups
            SET state = CASE state WHEN 'creating' THEN 'review_create' ELSE 'review_welcome' END
            WHERE archived_at IS NULL AND state IN ('creating', 'sending')
                AND (%s::uuid IS NULL OR seller_id = %s)
            """,
            scope,
        ).rowcount
        if interrupted:
            logger.warning("Interrupted management group operations require review (%s)", interrupted)

        if replace_missing and not replace_missing_group(db, seller_id):
            return

        db.execute(
            """
            INSERT INTO management_groups (seller_id, instance_id)
            SELECT seller.id, instance.id FROM sellers AS seller
            JOIN whatsapp_instances AS instance ON instance.seller_id = seller.id
            WHERE seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                AND instance.connection_status = 'connected' AND (%s::uuid IS NULL OR seller.id = %s)
            ON CONFLICT (seller_id) WHERE archived_at IS NULL DO NOTHING
            """,
            scope,
        )
        ready = db.execute(
            """
            SELECT group_link.id, group_link.state FROM management_groups AS group_link
            JOIN sellers AS seller ON seller.id = group_link.seller_id
            JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
            WHERE group_link.archived_at IS NULL
                AND group_link.state IN ('pending', 'linked') AND group_link.next_attempt_at <= now()
                AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                AND instance.connection_status = 'connected' AND (%s::uuid IS NULL OR seller.id = %s)
            ORDER BY group_link.next_attempt_at, group_link.seller_id LIMIT %s
            """,
            (*scope, BATCH_SIZE),
        ).fetchall()
        for group_link_id, state in ready:
            advanced = advance(db, group_link_id, state)
            if advanced and state == "pending":
                advance(db, group_link_id, "linked")

        if seller_id is not None:
            current = db.execute(
                "SELECT state FROM management_groups WHERE seller_id = %s AND archived_at IS NULL",
                (seller_id,),
            ).fetchone()
            print("Estado do grupo =", current[0] if current else "sem vínculo elegível")


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision management groups for connected sellers")
    parser.add_argument("--seller-id", type=UUID)
    parser.add_argument("--replace-missing", action="store_true", help="Substituir o grupo que o vendedor deixou")
    args = parser.parse_args()
    try:
        run(args.seller_id, replace_missing=args.replace_missing)
    except GroupReplacementUnavailable as error:
        logger.error("%s", error)
        raise SystemExit(1) from None
    except psycopg.Error as error:
        logger.error("Management group processing failed (%s)", type(error).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
