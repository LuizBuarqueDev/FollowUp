import logging
from threading import Event
from uuid import UUID

from app.contacts import repository
from app.core.database import connect, try_worker_lock
from app.sellers.repository import lock_status_and_phone
from app.whatsapp import evolution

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
    seller_id = repository.reserve_receipt(db, event_id)
    if seller_id is None:
        return
    with db.transaction():
        seller = lock_status_and_phone(db, seller_id)
        receipt = repository.receipt_target(db, event_id)
        if not seller or seller[0] != "active" or seller[1] is None or not receipt:
            repository.set_receipt_state(db, event_id, "skipped")
            return

        instance_key, group_jid, name, state, due_at, new = receipt
        try:
            connected = evolution.confirmed_owner(instance_key, seller[1])
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            repository.defer_receipt(db, event_id)
            return

        if new:
            text = f"Contato {name} cadastrado. Prazo inicial do acompanhamento em {due_at} (horário de Brasília)."
        else:
            text = f"Contato {name} já cadastrado. Acompanhamento {FOLLOWUP_STATES[state]}. Prazo original em {due_at} (horário de Brasília)."
        try:
            message_id = evolution.send_group_text(instance_key, group_jid, text)
        except evolution.EvolutionUnavailable:
            repository.set_receipt_state(db, event_id, "review")
            logger.warning("Confirmação de cadastro de contato em revisão.")
            return
        repository.set_receipt_state(db, event_id, "accepted", message_id)


def run(stop: Event) -> None:
    if stop.is_set():
        return
    with connect() as db:
        db.autocommit = True
        if not try_worker_lock(db, LOCK):
            return
        repository.review_interrupted_receipts(db)
        for event_id in repository.due_receipts(db, BATCH_SIZE):
            if stop.is_set():
                return
            send_receipt(db, event_id)
