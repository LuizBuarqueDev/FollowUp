import logging
from threading import Event
from uuid import UUID

from app import evolution
from app.config import evolution_webhook_token
from app.database import connect
from app.management_groups import confirmed_owner

LOCK = (67745, 5)
BATCH_SIZE = 10
logger = logging.getLogger(__name__)
FOLLOWUP_STATES = {
    "pending": "pendente",
    "blocked": "bloqueado",
    "processing": "em andamento",
    "sent": "enviado",
    "uncertain": "em revisão",
    "failed": "com falha",
    "cancelled": "cancelado",
}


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
            SELECT instance.provider_instance_key, group_link.provider_group_id, customer.name,
                   followup.state, to_char(followup.due_at AT TIME ZONE 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI'),
                   receipt.new_customer
            FROM contact_receipts AS receipt
            JOIN processed_events AS event ON event.id = receipt.event_id
            JOIN management_groups AS group_link ON group_link.id = event.group_id
            JOIN whatsapp_instances AS instance ON instance.id = event.instance_id
            JOIN followups AS followup ON followup.id = receipt.followup_id
            JOIN customers AS customer ON customer.id = followup.customer_id
            WHERE receipt.event_id = %s AND group_link.archived_at IS NULL AND group_link.provider_group_id IS NOT NULL
            """,
            (event_id,),
        ).fetchone()
        if not seller or seller[0] != "active" or seller[1] is None or not receipt:
            db.execute("UPDATE contact_receipts SET state = 'skipped' WHERE event_id = %s", (event_id,))
            return

        instance_key, group_jid, name, state, due_at, new = receipt
        try:
            connected = confirmed_owner(instance_key, seller[1])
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

        if new:
            text = f"Contato {name} cadastrado. Prazo inicial do acompanhamento em {due_at} (horário de Brasília)."
        else:
            text = f"Contato {name} já cadastrado. Acompanhamento {FOLLOWUP_STATES[state]}. Prazo original em {due_at} (horário de Brasília)."
        try:
            message_id = evolution.send_group_text(instance_key, group_jid, text)
        except evolution.EvolutionUnavailable:
            db.execute("UPDATE contact_receipts SET state = 'review' WHERE event_id = %s", (event_id,))
            logger.warning("Confirmação de cadastro de contato em revisão.")
            return
        db.execute(
            "UPDATE contact_receipts SET state = 'accepted', provider_message_id = %s WHERE event_id = %s",
            (message_id, event_id),
        )


def run(stop: Event) -> None:
    if stop.is_set() or evolution_webhook_token() is None:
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
