import logging
from collections import Counter
from threading import Event
from typing import NamedTuple
from uuid import UUID

import psycopg

from app import evolution
from app.database import connect
from app.management_groups import confirmed_owner


BATCH_SIZE = 5
POLL_SECONDS = 5
RETRY_SECONDS = 60
MAX_ATTEMPTS = 3
logger = logging.getLogger("uvicorn.error").getChild("followups")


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
            SELECT id FROM followups WHERE state = 'processing' AND reservation_expires_at <= clock_timestamp()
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
                SELECT id FROM followups WHERE state = 'pending' AND due_at <= clock_timestamp()
                    AND next_attempt_at <= clock_timestamp()
                ORDER BY due_at, id LIMIT %s FOR UPDATE SKIP LOCKED
            )
            UPDATE followups SET state = 'processing', reservation_id = gen_random_uuid(),
                reservation_expires_at = clock_timestamp() + interval '2 minutes'
            WHERE id IN (SELECT id FROM due) RETURNING id, seller_id, reservation_id
            """,
            (BATCH_SIZE,),
        ).fetchall()
    return [Claim(*row) for row in rows]


def locked_delivery(db, claim: Claim) -> Delivery | None:
    seller = db.execute(
        "SELECT status, phone_e164 FROM sellers WHERE id = %s FOR UPDATE", (claim.seller_id,),
    ).fetchone()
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


def ineligible_state(delivery: Delivery) -> str | None:
    if delivery.cancelled or delivery.consent == 'revoked':
        return 'cancelled'
    if delivery.consent != 'granted':
        return 'blocked'
    if delivery.seller_status != 'active' or not delivery.owner_phone or not delivery.instance_key:
        return 'pending'
    return None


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


def prepare_attempt(claim: Claim) -> Delivery | str:
    with connect() as db:
        delivery = locked_delivery(db, claim)
        if delivery is None:
            return 'deferred'
        state = ineligible_state(delivery)
        if state is not None:
            return settle(db, claim, state, RETRY_SECONDS if state == 'pending' else 0)
        try:
            connected = confirmed_owner(delivery.instance_key, delivery.owner_phone)
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            return settle(db, claim, 'pending', RETRY_SECONDS)
        db.execute(
            """
            INSERT INTO message_logs (id, seller_id, instance_id, followup_id, template_id, state)
            VALUES (%s, %s, %s, %s, %s, 'sending')
            """,
            (claim.reservation_id, claim.seller_id, delivery.instance_id, claim.followup_id, delivery.template_id),
        )
    return delivery


def deliver(claim: Claim) -> str:
    prepared = prepare_attempt(claim)
    if isinstance(prepared, str):
        return prepared
    with connect() as db:
        delivery = locked_delivery(db, claim)
        if delivery is None:
            return 'deferred'
        state = ineligible_state(delivery)
        if state is None and (
            delivery.instance_id != prepared.instance_id or delivery.owner_phone != prepared.owner_phone
            or delivery.customer_phone != prepared.customer_phone or delivery.template_id != prepared.template_id
        ):
            state = 'pending'
        if state is not None:
            finish_attempt(db, claim, 'cancelled', 'eligibility_changed_before_send')
            return settle(db, claim, state, RETRY_SECONDS if state == 'pending' else 0)

        try:
            message_id = evolution.send_customer_text(delivery.instance_key, delivery.customer_phone, prepared.text)
        except evolution.EvolutionHTTPError as error:
            if error.status_code == 429:
                finish_attempt(db, claim, 'rejected', 'rate_limited')
                attempts = db.execute(
                    "SELECT count(*) FROM message_logs WHERE followup_id = %s AND reason = 'rate_limited'",
                    (claim.followup_id,),
                ).fetchone()[0]
                if attempts < MAX_ATTEMPTS:
                    return settle(db, claim, 'pending', RETRY_SECONDS * attempts)
                return settle(db, claim, 'failed')
            if error.status_code in (401, 403):
                finish_attempt(db, claim, 'rejected', 'provider_forbidden')
                return settle(db, claim, 'failed')
            finish_attempt(db, claim, 'uncertain', 'provider_result_unknown')
            return settle(db, claim, 'uncertain')
        except evolution.EvolutionUnavailable:
            finish_attempt(db, claim, 'uncertain', 'provider_result_unknown')
            return settle(db, claim, 'uncertain')

        finish_attempt(db, claim, 'accepted', message_id=message_id)
        return settle(db, claim, 'sent')


def serve_followups(stop: Event) -> None:
    while not stop.is_set():
        try:
            claims = claim_due()
            results = Counter()
            for claim in claims:
                if stop.is_set():
                    return
                try:
                    results[deliver(claim)] += 1
                except Exception as error:
                    logger.warning("Falha no processamento de acompanhamento (%s)", type(error).__name__)
            if claims:
                logger.info("Ciclo de acompanhamentos (%s reservados, %s)", len(claims), dict(results))
        except psycopg.Error as error:
            logger.warning("Fila de acompanhamentos indisponível (%s)", type(error).__name__)
        stop.wait(POLL_SECONDS)
