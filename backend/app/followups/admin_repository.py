from datetime import datetime
from uuid import UUID

from psycopg import Connection


def find_customer_followup(db: Connection, seller_id: UUID, phone: str) -> tuple[UUID, UUID] | None:
    return db.execute(
        """
        SELECT c.id, f.id FROM customers c JOIN followups f ON f.customer_id = c.id AND f.seller_id = c.seller_id
        WHERE c.seller_id = %s AND c.phone_e164 = %s
        ORDER BY f.reference DESC LIMIT 1
        """,
        (seller_id, phone),
    ).fetchone()


def insert_consent(
    db: Connection, seller_id: UUID, customer_id: UUID, action: str, source: str, evidence: str, actor_id: UUID,
) -> None:
    db.execute(
        "INSERT INTO customer_consents (seller_id, customer_id, action, source, evidence, admin_id) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (seller_id, customer_id, action, source, evidence, actor_id),
    )


def unblock_followup(db: Connection, followup_id: UUID) -> None:
    db.execute(
        "UPDATE followups SET state = 'pending', next_attempt_at = clock_timestamp() "
        "WHERE id = %s AND state = 'blocked' AND cancel_requested_at IS NULL",
        (followup_id,),
    )


def cancel_followup(db: Connection, followup_id: UUID) -> None:
    db.execute(
        """
        UPDATE followups SET cancel_requested_at = COALESCE(cancel_requested_at, clock_timestamp()),
            state = CASE WHEN state IN ('pending', 'blocked') THEN 'cancelled' ELSE state END
        WHERE id = %s AND state IN ('pending', 'blocked', 'processing', 'uncertain')
        """,
        (followup_id,),
    )


def attempt_scope(db: Connection, attempt_id: UUID) -> tuple[UUID, UUID] | None:
    return db.execute("SELECT seller_id, followup_id FROM message_logs WHERE id = %s", (attempt_id,)).fetchone()


def lock_followup_state(db: Connection, followup_id: UUID) -> tuple[str, bool]:
    return db.execute(
        "SELECT state, cancel_requested_at IS NOT NULL FROM followups WHERE id = %s FOR UPDATE", (followup_id,),
    ).fetchone()


def reconcile_attempt(db: Connection, attempt_id: UUID, state: str, evidence: str, actor_id: UUID) -> bool:
    return db.execute(
        """
        UPDATE message_logs SET state = %s, reconciled_at = clock_timestamp(), reconciled_by = %s,
            reconciliation_evidence = %s WHERE id = %s AND state = 'uncertain'
        """,
        (state, actor_id, evidence, attempt_id),
    ).rowcount == 1


def reschedule_with_state(db: Connection, followup_id: UUID, state: str) -> None:
    db.execute(
        "UPDATE followups SET state = %s, next_attempt_at = clock_timestamp() WHERE id = %s",
        (state, followup_id),
    )


def status_and_due_time(db: Connection, followup_id: UUID) -> tuple[str, datetime]:
    return db.execute(
        "SELECT state, due_at AT TIME ZONE 'America/Sao_Paulo' FROM followups WHERE id = %s", (followup_id,),
    ).fetchone()


def latest_attempt(db: Connection, followup_id: UUID) -> tuple[UUID, str, str | None] | None:
    return db.execute(
        "SELECT id, state, reason FROM message_logs WHERE followup_id = %s ORDER BY created_at DESC, id DESC LIMIT 1",
        (followup_id,),
    ).fetchone()


def activate_template(db: Connection, text: str, actor_id: UUID) -> None:
    (template_id,) = db.execute(
        "INSERT INTO message_templates (body, admin_id) VALUES (%s, %s) RETURNING id", (text, actor_id),
    ).fetchone()
    db.execute("UPDATE global_settings SET followup_template_id = %s WHERE singleton", (template_id,))
