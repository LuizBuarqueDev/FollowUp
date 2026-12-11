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


def defer(db, seller_id: UUID, state: str) -> None:
    db.execute(
        """
        UPDATE management_groups SET state = %s, next_attempt_at = now() + interval '1 minute'
        WHERE seller_id = %s
        """,
        (state, seller_id),
    )


def advance(db, seller_id: UUID, state: str) -> bool:
    creating = state == "pending"
    in_flight = "creating" if creating else "sending"
    review = "review_create" if creating else "review_welcome"

    # Commit the intention before issuing any request that changes WhatsApp.
    reserved = db.execute(
        "UPDATE management_groups SET state = %s WHERE seller_id = %s AND state = %s RETURNING id",
        (in_flight, seller_id, state),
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
            WHERE seller.id = %s AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                AND instance.connection_status = 'connected'
            FOR UPDATE OF seller
            """,
            (seller_id,),
        ).fetchone()
        if not target:
            defer(db, seller_id, state)
            return False
        name, phone, instance_key, group_id = target

        try:
            connected = evolution.instance_state(instance_key) == "open" and evolution.owner_phone(instance_key) == phone
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            defer(db, seller_id, state)
            return False

        try:
            if creating:
                group_id = evolution.create_management_group(
                    instance_key, f"Gerenciador de Clientes — {name}", GROUP_DESCRIPTION, phone,
                )
                db.execute(
                    "UPDATE management_groups SET provider_group_id = %s, state = 'linked' WHERE seller_id = %s",
                    (group_id, seller_id),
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
                    "UPDATE management_groups SET welcome_message_id = %s, state = 'complete' WHERE seller_id = %s",
                    (message_id, seller_id),
                )
        except evolution.EvolutionUnavailable:
            db.execute("UPDATE management_groups SET state = %s WHERE seller_id = %s", (review, seller_id))
            logger.warning("Management group requires review (%s)", review)
            return False
    return True


def run(seller_id: UUID | None = None) -> None:
    with connect() as db:
        db.autocommit = True
        # A new worker can inspect interrupted intents only after the old session releases this lock.
        if not db.execute("SELECT pg_try_advisory_lock(%s, %s)", WORKER_LOCK).fetchone()[0]:
            return

        scope = (seller_id, seller_id)
        interrupted = db.execute(
            """
            UPDATE management_groups
            SET state = CASE state WHEN 'creating' THEN 'review_create' ELSE 'review_welcome' END
            WHERE state IN ('creating', 'sending') AND (%s::uuid IS NULL OR seller_id = %s)
            """,
            scope,
        ).rowcount
        if interrupted:
            logger.warning("Interrupted management group operations require review (%s)", interrupted)

        db.execute(
            """
            INSERT INTO management_groups (seller_id, instance_id)
            SELECT seller.id, instance.id FROM sellers AS seller
            JOIN whatsapp_instances AS instance ON instance.seller_id = seller.id
            WHERE seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                AND instance.connection_status = 'connected' AND (%s::uuid IS NULL OR seller.id = %s)
            ON CONFLICT (seller_id) DO NOTHING
            """,
            scope,
        )
        ready = db.execute(
            """
            SELECT group_link.seller_id, group_link.state FROM management_groups AS group_link
            JOIN sellers AS seller ON seller.id = group_link.seller_id
            JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
            WHERE group_link.state IN ('pending', 'linked') AND group_link.next_attempt_at <= now()
                AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                AND instance.connection_status = 'connected' AND (%s::uuid IS NULL OR seller.id = %s)
            ORDER BY group_link.next_attempt_at, group_link.seller_id LIMIT %s
            """,
            (*scope, BATCH_SIZE),
        ).fetchall()
        for candidate_id, state in ready:
            advanced = advance(db, candidate_id, state)
            if advanced and state == "pending":
                advance(db, candidate_id, "linked")


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision management groups for connected sellers")
    parser.add_argument("--seller-id", type=UUID)
    args = parser.parse_args()
    try:
        run(args.seller_id)
    except psycopg.Error as error:
        logger.error("Management group processing failed (%s)", type(error).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
