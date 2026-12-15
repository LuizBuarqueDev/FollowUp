from decimal import Decimal
from typing import NamedTuple
from uuid import UUID

from app.core.database import connect
from app.sellers.repository import lock_status_and_phone


BATCH_SIZE = 5


class Claim(NamedTuple):
    followup_id: UUID
    seller_id: UUID
    reservation_id: UUID


class Delivery(NamedTuple):
    cancelled: bool
    seller_status: str
    owner_phone: str | None
    customer_phone: str
    consent: str | None
    instance_id: UUID | None
    instance_key: str | None
    template_id: int
    text: str


def recover_expired(db) -> None:
    db.execute(
        """
        WITH expired AS (
            SELECT id FROM followups WHERE state = 'processing' AND reservation_expires_at <= statement_timestamp()
            LIMIT 100 FOR UPDATE SKIP LOCKED
        ), expired_attempts AS (
            UPDATE message_logs SET state = 'uncertain', reason = 'interrupted_attempt', completed_at = clock_timestamp()
            WHERE state = 'sending' AND followup_id IN (SELECT id FROM expired) RETURNING followup_id
        )
        UPDATE followups SET reservation_id = NULL, reservation_expires_at = NULL,
            state = CASE WHEN id IN (SELECT followup_id FROM expired_attempts) THEN 'uncertain'
                WHEN cancel_requested_at IS NOT NULL THEN 'cancelled' ELSE 'pending' END
        WHERE id IN (SELECT id FROM expired)
        """
    )


def claim_due() -> list[Claim]:
    with connect() as db:
        recover_expired(db)
        rows = db.execute(
            """
            WITH due AS (
                SELECT f.id FROM followups f WHERE f.state IN ('pending', 'blocked')
                    AND f.due_at <= statement_timestamp()
                    AND f.next_attempt_at <= statement_timestamp()
                    AND NOT EXISTS (
                        SELECT 1 FROM message_logs attempt WHERE attempt.followup_id = f.id
                            AND attempt.state IN ('sending', 'accepted', 'uncertain')
                    )
                ORDER BY f.due_at, f.id LIMIT %s FOR UPDATE OF f SKIP LOCKED
            )
            UPDATE followups SET state = 'processing', reservation_id = gen_random_uuid(),
                reservation_expires_at = clock_timestamp() + interval '2 minutes'
            WHERE id IN (SELECT id FROM due) RETURNING id, seller_id, reservation_id
            """,
            (BATCH_SIZE,),
        ).fetchall()
    return [Claim(*row) for row in rows]


def locked_delivery(db, claim: Claim) -> Delivery | None:
    seller = lock_status_and_phone(db, claim.seller_id)
    if seller is None:
        return None
    row = db.execute(
        """
        SELECT f.cancel_requested_at IS NOT NULL, c.phone_e164,
            (SELECT action FROM customer_consents WHERE customer_id = c.id AND seller_id = f.seller_id
                ORDER BY id DESC LIMIT 1), i.id, i.provider_instance_key, template.id, template.body
        FROM followups f JOIN customers c ON c.id = f.customer_id AND c.seller_id = f.seller_id
        LEFT JOIN whatsapp_instances i ON i.seller_id = f.seller_id
        JOIN global_settings settings ON settings.singleton
        JOIN message_templates template ON template.id = settings.followup_template_id
        WHERE f.id = %s AND f.seller_id = %s AND f.state = 'processing' AND f.reservation_id = %s
            AND f.reservation_expires_at > clock_timestamp()
        FOR UPDATE OF f
        """,
        claim,
    ).fetchone()
    if row is None:
        return None
    cancelled, *details = row
    return Delivery(cancelled, *seller, *details)


def settle(db, claim: Claim, state: str, seconds: int = 0) -> str:
    db.execute(
        """
        UPDATE followups SET state = %s, reservation_id = NULL, reservation_expires_at = NULL,
            next_attempt_at = clock_timestamp() + %s * interval '1 second'
        WHERE id = %s AND reservation_id = %s
        """,
        (state, seconds, claim.followup_id, claim.reservation_id),
    )
    return 'deferred' if state == 'pending' else state


def finish_attempt(db, claim: Claim, state: str, reason: str | None = None, message_id: str | None = None) -> None:
    db.execute(
        """
        UPDATE message_logs SET state = %s, reason = %s, provider_message_id = %s, completed_at = clock_timestamp()
        WHERE id = %s AND state = 'sending'
        """,
        (state, reason, message_id, claim.reservation_id),
    )


def record_attempt(db, claim: Claim, delivery: Delivery) -> None:
    db.execute(
        """
        INSERT INTO message_logs (id, seller_id, instance_id, followup_id, template_id, state)
        VALUES (%s, %s, %s, %s, %s, 'sending')
        """,
        (claim.reservation_id, claim.seller_id, delivery.instance_id, claim.followup_id, delivery.template_id),
    )


def rate_limited_attempts(db, followup_id: UUID) -> int:
    return db.execute(
        "SELECT count(*) FROM message_logs WHERE followup_id = %s AND reason = 'rate_limited'", (followup_id,),
    ).fetchone()[0]


def waiting_entries(db, seller_id: UUID, limit: int) -> list[tuple[str, str, int, str, Decimal, int]]:
    return db.execute(
        """
        SELECT c.name, c.phone_e164, f.reference, f.state,
               extract(epoch FROM f.due_at - statement_timestamp()), count(*) OVER ()
        FROM followups f JOIN customers c ON c.id = f.customer_id AND c.seller_id = f.seller_id
        WHERE f.seller_id = %s AND f.state IN ('pending', 'processing', 'blocked')
            AND f.cancel_requested_at IS NULL
        ORDER BY (f.due_at <= statement_timestamp()), f.due_at, f.reference
        LIMIT %s
        """,
        (seller_id, limit),
    ).fetchall()
