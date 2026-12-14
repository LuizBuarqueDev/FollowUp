from app.core.database import connect
from app.followups.queue import Claim, Delivery, finish_attempt, locked_delivery, rate_limited_attempts, record_attempt, settle
from app.whatsapp import evolution


RETRY_SECONDS = 60
MAX_ATTEMPTS = 3


def ineligible_state(delivery: Delivery) -> str | None:
    if delivery.cancelled or delivery.consent == 'revoked':
        return 'cancelled'
    if delivery.consent != 'granted':
        return 'blocked'
    if delivery.seller_status != 'active' or not delivery.owner_phone or not delivery.instance_key:
        return 'pending'
    return None


def prepare_attempt(claim: Claim) -> Delivery | str:
    with connect() as db:
        delivery = locked_delivery(db, claim)
        if delivery is None:
            return 'deferred'
        state = ineligible_state(delivery)
        if state is not None:
            return settle(db, claim, state, RETRY_SECONDS if state == 'pending' else 0)
        try:
            connected = evolution.confirmed_owner(delivery.instance_key, delivery.owner_phone)
        except evolution.EvolutionUnavailable:
            connected = False
        if not connected:
            return settle(db, claim, 'pending', RETRY_SECONDS)
        record_attempt(db, claim, delivery)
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
                attempts = rate_limited_attempts(db, claim.followup_id)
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
