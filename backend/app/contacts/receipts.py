import logging
from threading import Event
from uuid import UUID

from app.core.database import connect
from app.followups.waiting_list import waiting_list_text
from app.whatsapp import evolution

LOCK = (67745, 5)
BATCH_SIZE = 10
logger = logging.getLogger(__name__)


def send_receipt(db, event_id: UUID) -> None:
    reserved = db.execute(
        "UPDATE contact_receipts SET state = 'sending' WHERE event_id = %s AND state = 'pending' RETURNING seller_id",
        (event_id,),
    ).fetchone()
    if not reserved:
        return
    seller_id = reserved[0]
    with db.transaction():
        seller = db.execute("SELECT status, phone_e164 FROM sellers WHERE id = %s FOR UPDATE", (seller_id,)).fetchone()
        receipt = db.execute(
            """
            SELECT instance.provider_instance_key, group_link.provider_group_id
            FROM contact_receipts AS receipt
            JOIN processed_events AS event ON event.id = receipt.event_id
            JOIN management_groups AS group_link ON group_link.id = event.group_id
            JOIN whatsapp_instances AS instance ON instance.id = event.instance_id
            WHERE receipt.event_id = %s AND group_link.archived_at IS NULL AND group_link.provider_group_id IS NOT NULL
                AND event.event_type = 'forwarded_contact'
            """,
            (event_id,),
        ).fetchone()
        if not seller or seller[0] != "active" or seller[1] is None or not receipt:
            db.execute("UPDATE contact_receipts SET state = 'skipped' WHERE event_id = %s", (event_id,))
            return

        instance_key, group_jid = receipt
        try:
            connected = evolution.confirmed_owner(instance_key, seller[1])
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            db.execute(
                """
                UPDATE contact_receipts SET state = 'pending', next_attempt_at = now() + interval '1 minute'
                WHERE event_id = %s
                """,
                (event_id,),
            )
            return

        text = waiting_list_text(db, seller_id)
        try:
            message_id = evolution.send_group_text(instance_key, group_jid, text)
        except evolution.EvolutionUnavailable:
            db.execute("UPDATE contact_receipts SET state = 'review' WHERE event_id = %s", (event_id,))
            logger.warning("Mensagem da fila de espera em revisão.")
            return
        db.execute(
            "UPDATE contact_receipts SET state = 'accepted', provider_message_id = %s WHERE event_id = %s",
            (message_id, event_id),
        )


def run(stop: Event) -> None:
    if stop.is_set():
        return
    with connect() as db:
        db.autocommit = True
        if not db.execute("SELECT pg_try_advisory_lock(%s, %s)", LOCK).fetchone()[0]:
            return
        db.execute("UPDATE contact_receipts SET state = 'review' WHERE state = 'sending'")
        events = db.execute(
            """
            SELECT event_id FROM contact_receipts WHERE state = 'pending' AND next_attempt_at <= now()
            ORDER BY next_attempt_at, event_id LIMIT %s
            """,
            (BATCH_SIZE,),
        ).fetchall()
        for (event_id,) in events:
            if stop.is_set():
                return
            send_receipt(db, event_id)
