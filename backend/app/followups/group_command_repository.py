from uuid import UUID

from psycopg import Connection


def followup_by_reference(db: Connection, seller_id: UUID, reference: int) -> UUID | None:
    row = db.execute(
        "SELECT id FROM followups WHERE seller_id = %s AND reference = %s", (seller_id, reference),
    ).fetchone()
    return row[0] if row else None


def followup_by_shared_card(
    db: Connection, scope: tuple[UUID, UUID, UUID], message_id: str, phone: str,
) -> UUID | None:
    row = db.execute(
        """
        SELECT followup.id FROM processed_events AS event
        JOIN contact_receipts AS receipt ON receipt.event_id = event.id AND receipt.seller_id = event.seller_id
        JOIN followups AS followup ON followup.id = receipt.followup_id AND followup.seller_id = event.seller_id
        JOIN customers AS customer ON customer.id = followup.customer_id AND customer.seller_id = followup.seller_id
        WHERE event.instance_id = %s AND event.seller_id = %s AND event.group_id = %s
            AND event.event_type = 'forwarded_contact' AND event.dedupe_key = %s AND customer.phone_e164 = %s
        """,
        (*scope, message_id, phone),
    ).fetchone()
    return row[0] if row else None


def change_deadline(db: Connection, seller_id: UUID, followup_id: UUID, days: int) -> bool:
    return db.execute(
        """
        UPDATE followups AS followup
        SET due_at = transaction_timestamp() + %s * interval '24 hours', state = 'pending'
        WHERE followup.seller_id = %s AND followup.id = %s AND followup.state IN ('pending', 'blocked')
            AND followup.cancel_requested_at IS NULL
            AND NOT EXISTS (
                SELECT 1 FROM message_logs attempt WHERE attempt.followup_id = followup.id
                    AND attempt.state IN ('sending', 'uncertain', 'accepted')
            )
        RETURNING followup.id
        """,
        (days, seller_id, followup_id),
    ).fetchone() is not None


def cancel_queued_followup(db: Connection, seller_id: UUID, followup_id: UUID) -> bool:
    return db.execute(
        """
        UPDATE followups AS followup
        SET cancel_requested_at = statement_timestamp(),
            state = CASE WHEN followup.state = 'processing' THEN followup.state ELSE 'cancelled' END
        WHERE followup.seller_id = %s AND followup.id = %s AND followup.state IN ('pending', 'blocked', 'processing')
            AND followup.cancel_requested_at IS NULL
            AND NOT EXISTS (
                SELECT 1 FROM message_logs attempt WHERE attempt.followup_id = followup.id
                    AND attempt.state IN ('uncertain', 'accepted')
            )
        RETURNING followup.id
        """,
        (seller_id, followup_id),
    ).fetchone() is not None
