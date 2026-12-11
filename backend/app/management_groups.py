import argparse
import logging
from datetime import datetime
from typing import NamedTuple
from uuid import UUID

import psycopg

from app import evolution
from app.database import connect

BATCH_SIZE = 10
RECONNECT_BATCH_SIZE = 2
WORKER_LOCK = (67745, 4)
GROUP_DESCRIPTION = (
    "Encaminhe aqui o cartão de contato de cada cliente que deseja acompanhar."
)
logger = logging.getLogger(__name__)


class GroupReplacementUnavailable(RuntimeError):
    pass


class GroupTarget(NamedTuple):
    id: UUID
    instance_id: UUID
    group_id: str | None
    name: str
    phone: str
    instance_key: str
    connected_at: datetime | None
    missing_connection_at: datetime | None


def confirmed_owner(instance_key: str, phone: str) -> bool:
    return evolution.instance_state(instance_key) == "open" and evolution.owner_phone(instance_key) == phone


def group_target(db, seller_id: UUID, states: list[str], *, lock: bool = False) -> GroupTarget | None:
    query = """
        SELECT group_link.id, group_link.instance_id, group_link.provider_group_id,
               seller.name, seller.phone_e164, instance.provider_instance_key,
               instance.connected_at, group_link.missing_connection_at
        FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE seller.id = %s AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected' AND group_link.archived_at IS NULL
            AND group_link.state = ANY(%s)
    """
    if lock:
        query += " FOR UPDATE OF seller, group_link"
    row = db.execute(query, (seller_id, states)).fetchone()
    return GroupTarget(*row) if row else None


def confirmed_groups(target: GroupTarget) -> dict[str, str | None]:
    try:
        connected = confirmed_owner(target.instance_key, target.phone)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao confirmar o titular no Evolution ({error}).") from None
    if not connected:
        raise GroupReplacementUnavailable("O Evolution não confirmou a conexão do titular.")
    try:
        return evolution.participating_groups(target.instance_key)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao consultar a lista de grupos no Evolution ({error}).") from None


def replace_missing_group(db, seller_id: UUID, *, after_reconnect: bool = False) -> bool:
    states = ["complete"] if after_reconnect else ["linked", "complete", "review_welcome"]
    target = group_target(db, seller_id, states)
    if not target or target.group_id is None:
        raise GroupReplacementUnavailable("Nenhum grupo vinculado elegível para substituição.")

    groups = confirmed_groups(target)
    try:
        available = target.group_id in groups or evolution.group_is_accessible(target.instance_key, target.group_id)
    except evolution.EvolutionUnavailable as error:
        raise GroupReplacementUnavailable(f"Falha ao verificar o grupo vinculado no Evolution ({error}).") from None

    # A consulta ao Evolution pode demorar. Confirme o vínculo sob bloqueio antes de alterá-lo.
    with db.transaction():
        if group_target(db, seller_id, states, lock=True) != target:
            raise GroupReplacementUnavailable("O cadastro mudou durante a consulta. O vínculo foi mantido.")
        if available:
            db.execute(
                "UPDATE management_groups SET checked_connection_at = %s, missing_connection_at = NULL WHERE id = %s",
                (target.connected_at, target.id),
            )
            if not after_reconnect:
                print("O grupo vinculado continua acessível. O vínculo foi mantido.")
            return False
        if after_reconnect and target.missing_connection_at != target.connected_at:
            db.execute(
                """
                UPDATE management_groups SET missing_connection_at = %s, next_attempt_at = now() + interval '1 minute'
                WHERE id = %s
                """,
                (target.connected_at, target.id),
            )
            return False
        db.execute("UPDATE management_groups SET archived_at = now() WHERE id = %s", (target.id,))
        db.execute(
            "INSERT INTO management_groups (seller_id, instance_id, checked_connection_at) VALUES (%s, %s, %s)",
            (seller_id, target.instance_id, target.connected_at),
        )
    return True


def check_reconnected_groups(db, seller_id: UUID | None) -> None:
    reconnects = db.execute(
        """
        SELECT group_link.id, group_link.seller_id FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE group_link.archived_at IS NULL AND group_link.state = 'complete'
            AND group_link.next_attempt_at <= now() AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected' AND instance.connected_at IS NOT NULL
            AND group_link.checked_connection_at IS DISTINCT FROM instance.connected_at
            AND (%s::uuid IS NULL OR seller.id = %s)
        ORDER BY group_link.next_attempt_at, group_link.id LIMIT %s
        """,
        (seller_id, seller_id, RECONNECT_BATCH_SIZE),
    ).fetchall()
    for group_link_id, candidate_id in reconnects:
        try:
            replace_missing_group(db, candidate_id, after_reconnect=True)
        except GroupReplacementUnavailable as error:
            # A failed check cannot serve as evidence that the group disappeared.
            db.execute(
                """
                UPDATE management_groups SET missing_connection_at = NULL,
                    next_attempt_at = now() + interval '1 minute'
                WHERE id = %s
                """,
                (group_link_id,),
            )
            logger.warning("Verificação após reconexão adiada (%s)", error)


def recover_reviewed_creation(db, seller_id: UUID, group_id: str | None) -> None:
    states = ["review_create"]
    target = group_target(db, seller_id, states)
    if not target:
        raise GroupReplacementUnavailable("Nenhuma criação em revisão para este vendedor.")

    groups = confirmed_groups(target)
    history = dict(db.execute(
        """
        SELECT provider_group_id, id FROM management_groups
        WHERE seller_id = %s AND instance_id = %s AND archived_at IS NOT NULL AND provider_group_id IS NOT NULL
        ORDER BY archived_at DESC, id
        """,
        (seller_id, target.instance_id),
    ).fetchall())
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
        if group_target(db, seller_id, states, lock=True) != target:
            raise GroupReplacementUnavailable("O cadastro mudou durante a consulta. A revisão foi mantida.")
        if group_id in history:
            db.execute("UPDATE management_groups SET archived_at = now() WHERE id = %s", (target.id,))
            db.execute(
                """
                UPDATE management_groups SET archived_at = NULL, checked_connection_at = %s,
                    missing_connection_at = NULL, next_attempt_at = now() WHERE id = %s
                """,
                (target.connected_at, history[group_id]),
            )
        else:
            state = "linked" if group_id else "pending"
            db.execute(
                """
                UPDATE management_groups SET provider_group_id = %s, state = %s,
                    checked_connection_at = %s, missing_connection_at = NULL, next_attempt_at = now()
                WHERE id = %s
                """,
                (group_id, state, target.connected_at, target.id),
            )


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
            SELECT seller.name, seller.phone_e164, instance.provider_instance_key, group_link.provider_group_id,
                   instance.connected_at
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
        name, phone, instance_key, group_id, connected_at = target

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
                    instance_key, evolution.management_group_subject(name), GROUP_DESCRIPTION, phone,
                )
                db.execute(
                    """
                    UPDATE management_groups SET provider_group_id = %s, state = 'linked',
                        checked_connection_at = %s, missing_connection_at = NULL WHERE id = %s
                    """,
                    (group_id, connected_at, group_link_id),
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
        except evolution.EvolutionUnavailable as error:
            db.execute("UPDATE management_groups SET state = %s WHERE id = %s", (review, group_link_id))
            logger.warning("Management group requires review (%s, %s)", review, error)
            return False
    return True


def run(
    seller_id: UUID | None = None, *, replace_missing: bool = False, adopt_group: str | None = None,
    retry_reviewed: bool = False,
) -> None:
    recovering_review = adopt_group is not None or retry_reviewed
    if (replace_missing or recovering_review) and seller_id is None:
        raise GroupReplacementUnavailable("A recuperação exige o UUID de um vendedor.")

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
        if recovering_review:
            recover_reviewed_creation(db, seller_id, adopt_group)
        if not replace_missing and not recovering_review:
            check_reconnected_groups(db, seller_id)

        db.execute(
            """
            INSERT INTO management_groups (seller_id, instance_id, checked_connection_at)
            SELECT seller.id, instance.id, instance.connected_at FROM sellers AS seller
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
