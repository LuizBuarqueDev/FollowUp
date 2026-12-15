from pathlib import Path
from uuid import UUID

from app.admin.repository import active_admin_id
from app.followups import admin_repository as repository
from app.sellers.repository import lock_seller_row


def admin_id(db, email: str) -> UUID:
    actor_id = active_admin_id(db, email)
    if actor_id is None:
        raise ValueError("Administrador ativo não encontrado.")
    return actor_id


def customer_followup(db, seller_id: UUID, phone: str):
    row = repository.find_customer_followup(db, seller_id, phone)
    if row is None:
        raise ValueError("Contato desse vendedor ainda não cadastrado.")
    return row


def record_consent(db, seller_id: UUID, phone: str, action: str, source: str, evidence: str, actor_id: UUID) -> None:
    lock_seller_row(db, seller_id)
    customer_id, followup_id = customer_followup(db, seller_id, phone)
    repository.insert_consent(db, seller_id, customer_id, action, source, evidence, actor_id)
    if action == 'granted':
        repository.unblock_followup(db, followup_id)
    else:
        repository.cancel_followup(db, followup_id)


def reconcile(db, attempt_id: UUID, accepted: bool, evidence: str, actor_id: UUID) -> None:
    attempt = repository.attempt_scope(db, attempt_id)
    if attempt is None:
        raise ValueError("Tentativa não encontrada.")
    seller_id, followup_id = attempt
    lock_seller_row(db, seller_id)
    followup = repository.lock_followup_state(db, followup_id)
    if followup[0] != 'uncertain':
        raise ValueError("O acompanhamento não está em revisão.")
    attempt_state = 'accepted' if accepted else 'rejected'
    if not repository.reconcile_attempt(db, attempt_id, attempt_state, evidence, actor_id):
        raise ValueError("A tentativa não está em revisão.")
    followup_state = 'sent' if accepted else 'cancelled' if followup[1] else 'pending'
    repository.reschedule_with_state(db, followup_id, followup_state)


def read_status(db, seller_id: UUID, phone: str):
    _, followup_id = customer_followup(db, seller_id, phone)
    status = repository.status_and_due_time(db, followup_id)
    attempt = repository.latest_attempt(db, followup_id)
    return status, attempt


def save_template(db, file: Path, actor_id: UUID) -> None:
    text = file.read_text(encoding="utf-8").strip()
    if not 1 <= len(text) <= 4096 or "\x00" in text:
        raise ValueError("Informe um modelo de texto com até 4096 caracteres.")
    repository.activate_template(db, text, actor_id)


if __name__ == "__main__":
    from app.followups.admin_cli import main

    main()
