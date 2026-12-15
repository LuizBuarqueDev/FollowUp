import logging
from threading import Event
from uuid import UUID

from app.contacts import repository
from app.core.database import connect, try_worker_lock
from app.followups.group_command_text import COMMAND_QUEUE_HEADERS, COMMAND_REPLIES
from app.followups.waiting_list import empty_queue_text, waiting_list_text
from app.sellers.repository import lock_status_and_phone
from app.whatsapp import evolution

LOCK = (67745, 5)
BATCH_SIZE = 10
logger = logging.getLogger(__name__)


def receipt_text(db, seller_id: UUID, receipt: repository.ReceiptTarget) -> str:
    if receipt.command_result in COMMAND_REPLIES:
        return COMMAND_REPLIES[receipt.command_result]
    header = COMMAND_QUEUE_HEADERS.get(receipt.command_result, "")
    text = waiting_list_text(db, seller_id, header=header)
    if text is not None:
        return text
    if header:
        return f"{header}\n\nFila de espera vazia."
    return empty_queue_text(receipt.customer_name, receipt.followup_state, receipt.cancel_requested)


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

        try:
            connected = evolution.confirmed_owner(receipt.instance_key, seller[1])
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            repository.defer_receipt(db, event_id)
            return

        text = receipt_text(db, seller_id, receipt)
        try:
            message_id = evolution.send_group_text(receipt.instance_key, receipt.group_jid, text)
        except evolution.EvolutionUnavailable:
            repository.set_receipt_state(db, event_id, "review")
            logger.warning("Resposta no grupo em revisão.")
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
