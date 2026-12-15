import argparse
import logging
from threading import Event
from uuid import UUID

import psycopg

from app.core.database import connect, try_worker_lock
from app.followups.group_command_text import COMMAND_HELP
from app.followups.timing import followup_delay_label, followup_delay_minutes
from app.whatsapp import evolution, group_repository as repository
from app.whatsapp.group_repository import GroupTarget

BATCH_SIZE = 10
PAIRING_CHECK_BATCH_SIZE = 2
WORKER_LOCK = (67745, 4)
GROUP_DESCRIPTION = (
    "Compartilhe ou encaminhe aqui o cartão de contato de cada cliente que deseja acompanhar."
)
logger = logging.getLogger(__name__)


class GroupReplacementUnavailable(RuntimeError):
    pass


def confirmed_groups(target: GroupTarget) -> dict[str, str | None]:
    try:
        connected = evolution.confirmed_owner(target.instance_key, target.phone)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao confirmar o titular no Evolution ({error}).") from None
    if not connected:
        raise GroupReplacementUnavailable("O Evolution não confirmou a conexão do titular.")
    try:
        return evolution.participating_groups(target.instance_key)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao consultar a lista de grupos no Evolution ({error}).") from None


def replace_missing_group(db, seller_id: UUID, *, after_pairing: bool = False) -> bool:
    states = ["complete"] if after_pairing else ["linked", "complete", "review_welcome"]
    target = repository.group_target(db, seller_id, states)
    if not target or target.group_id is None:
        raise GroupReplacementUnavailable("Nenhum grupo vinculado elegível para substituição.")

    groups = confirmed_groups(target)
    try:
        available = target.group_id in groups or evolution.group_is_accessible(target.instance_key, target.group_id)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao verificar o grupo vinculado no Evolution ({error}).") from None

    # A consulta ao Evolution pode demorar. Confirme o vínculo sob bloqueio antes de alterá-lo.
    with db.transaction():
        if repository.group_target(db, seller_id, states, lock=True) != target:
            raise GroupReplacementUnavailable("O cadastro mudou durante a consulta. O vínculo foi mantido.")
        if available:
            repository.mark_pairing_checked(db, target.id, target.qr_paired_at)
            if not after_pairing:
                print("O grupo vinculado continua acessível. O vínculo foi mantido.")
            return False
        if after_pairing and target.missing_connection_at != target.qr_paired_at:
            repository.defer_pairing_check(db, target.id, target.qr_paired_at)
            return False
        repository.archive_group(db, target.id)
        repository.insert_replacement(db, seller_id, target.instance_id, target.qr_paired_at)
    return True


def check_paired_groups(db, seller_id: UUID | None, stop: Event | None) -> None:
    pairings = repository.due_pairing_checks(db, seller_id, PAIRING_CHECK_BATCH_SIZE)
    for group_link_id, candidate_id, paired_at in pairings:
        if stop is not None and stop.is_set():
            return
        try:
            replace_missing_group(db, candidate_id, after_pairing=True)
        except GroupReplacementUnavailable as error:
            repository.mark_pairing_checked(db, group_link_id, paired_at)
            logger.warning("Verificação após pareamento inconclusiva (%s)", error)


def recover_reviewed_creation(db, seller_id: UUID, group_id: str | None) -> None:
    states = ["review_create"]
    target = repository.group_target(db, seller_id, states)
    if not target:
        raise GroupReplacementUnavailable("Nenhuma criação em revisão para este vendedor.")

    groups = confirmed_groups(target)
    history = repository.archived_group_ids(db, seller_id, target.instance_id)
    subject = evolution.management_group_subject(target.name)
    candidates = {jid for jid, title in groups.items() if jid in history or title == subject}
    if group_id is None and not candidates and history:
        previous_group = next(iter(history))
        try:
            if evolution.group_is_accessible(target.instance_key, previous_group):
                candidates.add(previous_group)
        except evolution.EvolutionUnavailable as error:
            raise GroupReplacementUnavailable(f"Falha ao conferir o grupo anterior no Evolution ({error}).") from None
    if group_id is not None and group_id not in candidates:
        raise GroupReplacementUnavailable("O grupo informado não foi confirmado para o vendedor.")
    if group_id is None and candidates:
        print("Identificadores a conferir no WhatsApp =", ", ".join(sorted(candidates)))
        raise GroupReplacementUnavailable("Existe grupo candidato. Confirme o grupo e use --adopt-group.")

    with db.transaction():
        if repository.group_target(db, seller_id, states, lock=True) != target:
            raise GroupReplacementUnavailable("O cadastro mudou durante a consulta. A revisão foi mantida.")
        if group_id in history:
            repository.archive_group(db, target.id)
            repository.restore_archived_group(db, history[group_id], target.qr_paired_at)
        else:
            state = "linked" if group_id else "pending"
            repository.resolve_creation(db, target.id, group_id, state, target.qr_paired_at)


def advance(db, group_link_id: UUID, state: str) -> bool:
    creating = state == "pending"
    in_flight = "creating" if creating else "sending"
    review = "review_create" if creating else "review_welcome"

    # Commit the intention before issuing any request that changes WhatsApp.
    if not repository.reserve(db, group_link_id, state, in_flight):
        return False

    with db.transaction():
        target = repository.lock_ready_target(db, group_link_id)
        if not target:
            repository.defer(db, group_link_id, state)
            return False
        name, phone, instance_key, group_id, paired_at = target

        try:
            connected = evolution.confirmed_owner(instance_key, phone)
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            repository.defer(db, group_link_id, state)
            return False

        try:
            if creating:
                group_id = evolution.create_management_group(
                    instance_key, evolution.management_group_subject(name), GROUP_DESCRIPTION, phone,
                )
                repository.record_created_group(db, group_link_id, group_id, paired_at)
            else:
                delay = followup_delay_label(followup_delay_minutes(db))
                text = (
                    "Olá! Este grupo será usado para gerenciar seus acompanhamentos.\n\n"
                    "Para cadastrar um cliente, compartilhe ou encaminhe o cartão de contato dele para este grupo.\n\n"
                    f"O prazo padrão de acompanhamento é de {delay}.\n\n"
                    f"{COMMAND_HELP}"
                )
                message_id = evolution.send_group_text(instance_key, group_id, text)
                repository.record_welcome(db, group_link_id, message_id)
        except evolution.EvolutionUnavailable as error:
            repository.mark_review(db, group_link_id, review)
            logger.warning("Management group requires review (%s, %s)", review, error)
            return False
    return True


def run(
    seller_id: UUID | None = None, *, replace_missing: bool = False, adopt_group: str | None = None,
    retry_reviewed: bool = False, stop: Event | None = None,
) -> None:
    recovering_review = adopt_group is not None or retry_reviewed
    if (replace_missing or recovering_review) and seller_id is None:
        raise GroupReplacementUnavailable("A recuperação exige o UUID de um vendedor.")

    with connect() as db:
        db.autocommit = True
        # A new worker can inspect interrupted intents only after the old session releases this lock.
        if not try_worker_lock(db, WORKER_LOCK):
            if seller_id is not None:
                print("Outra execução está processando grupos.")
            return

        interrupted = repository.review_interrupted(db, seller_id)
        if interrupted:
            logger.warning("Interrupted management group operations require review (%s)", interrupted)

        if replace_missing and not replace_missing_group(db, seller_id):
            return
        if recovering_review:
            recover_reviewed_creation(db, seller_id, adopt_group)
        if not replace_missing and not recovering_review:
            check_paired_groups(db, seller_id, stop)
        ready = repository.due_groups(db, seller_id, BATCH_SIZE)
        for group_link_id, state in ready:
            if stop is not None and stop.is_set():
                return
            advanced = advance(db, group_link_id, state)
            if advanced and state == "pending" and (stop is None or not stop.is_set()):
                advance(db, group_link_id, "linked")

        if seller_id is not None:
            current = repository.current_state(db, seller_id)
            print("Estado do grupo =", current or "sem vínculo elegível")


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision management groups for connected sellers")
    parser.add_argument("--seller-id", type=UUID)
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument("--replace-missing", action="store_true", help="Substituir o grupo que o vendedor deixou")
    operations.add_argument("--adopt-group", metavar="GROUP_JID", help="Vincular o grupo confirmado em uma revisão")
    operations.add_argument("--retry-reviewed-create", action="store_true", help="Repetir uma criação após conferência")
    args = parser.parse_args()
    try:
        run(
            args.seller_id, replace_missing=args.replace_missing, adopt_group=args.adopt_group,
            retry_reviewed=args.retry_reviewed_create,
        )
    except GroupReplacementUnavailable as error:
        logger.error("%s", error)
        raise SystemExit(1) from None
    except psycopg.Error as error:
        logger.error("Management group processing failed (%s)", type(error).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
