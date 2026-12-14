import argparse
import hashlib
import logging
from threading import Event
from urllib.parse import quote
from uuid import UUID

import psycopg

from app.core.database import connect
from app.core.service_settings import initialize_contact_settings
from app.whatsapp import evolution


CALLBACK_URL = "http://backend:8000/internal/v1/webhooks/evolution"
CALLBACK_HEADER = "X-FollowUp-Webhook-Token"
CONTACT_EVENTS = ["MESSAGES_UPSERT"]
WORKER_LOCK = (67745, 6)
BATCH_SIZE = 10
logger = logging.getLogger(__name__)


def apply_provider_subscription(instance: str, token: str | None) -> None:
    enabled = token is not None
    instance_path = quote(instance, safe="")
    find_path = f"/webhook/find/{instance_path}"
    current = evolution.request(find_path, missing_allowed=True)
    if current is not None:
        if not isinstance(current, dict) or current.get("url") != CALLBACK_URL:
            raise RuntimeError("A instância tem outra configuração de webhook. Confira no Evolution.")
    elif not enabled:
        return

    events = CONTACT_EVENTS if enabled else []
    headers = {CALLBACK_HEADER: token} if enabled else {}
    if subscription_matches(current, enabled, events, headers):
        return
    evolution.request(
        f"/webhook/set/{instance_path}",
        {"webhook": {
            "url": CALLBACK_URL,
            "enabled": enabled,
            "byEvents": False,
            "base64": False,
            "events": events,
            "headers": headers,
        }},
    )
    if not subscription_matches(evolution.request(find_path), enabled, events, headers):
        raise RuntimeError("O Evolution retornou uma configuração diferente da solicitada.")


def subscription_matches(current, enabled: bool, events: list[str], headers: dict) -> bool:
    return (
        isinstance(current, dict)
        and current.get("url") == CALLBACK_URL
        and current.get("enabled") is enabled
        and current.get("events") == events
        and current.get("headers") == headers
        and current.get("webhookByEvents") is False
        and current.get("webhookBase64") is False
    )


def apply_subscription(db, seller_id: UUID, token: str | None, *, automatic: bool) -> None:
    row = db.execute(
        """
        SELECT instance.provider_instance_key, seller.status, instance.connection_status,
            seller.phone_e164, group_link.provider_group_id, instance.contact_webhook_paused,
            instance.contact_webhook_token_hash IS NOT NULL
        FROM whatsapp_instances AS instance
        JOIN sellers AS seller ON seller.id = instance.seller_id
        LEFT JOIN management_groups AS group_link ON group_link.instance_id = instance.id
            AND group_link.archived_at IS NULL
        WHERE seller.id = %s
        FOR UPDATE OF seller
        """,
        (seller_id,),
    ).fetchone()
    if row is None:
        if automatic:
            return
        raise RuntimeError("Este vendedor ainda não tem uma instância do WhatsApp.")

    instance, status, connection_status, phone, group_id, paused, managed = row
    eligible = (
        status == "active" and connection_status == "connected" and phone is not None and group_id is not None
    )
    if automatic:
        if paused:
            return
        if status != "active" and managed:
            token = None
        elif not eligible:
            return
    if token is not None:
        if not eligible:
            raise RuntimeError("O vendedor precisa estar ativo, com WhatsApp conectado e grupo vinculado.")
        if evolution.owner_phone(instance) != phone:
            raise RuntimeError("O titular conectado no Evolution diverge do vendedor cadastrado.")

    apply_provider_subscription(instance, token)
    db.execute(
        """
        UPDATE whatsapp_instances SET contact_webhook_token_hash = %s,
            contact_webhook_configured_at = clock_timestamp(), contact_webhook_next_attempt_at = now(),
            contact_webhook_paused = %s
        WHERE seller_id = %s
        """,
        (hashlib.sha256(token.encode()).digest() if token else None, not automatic and token is None, seller_id),
    )


def configure(seller_id: UUID, *, enabled: bool) -> None:
    token = initialize_contact_settings() if enabled else None
    with connect() as db:
        apply_subscription(db, seller_id, token, automatic=False)


def run(stop: Event, token: str) -> None:
    if stop.is_set():
        return
    with connect() as db:
        db.autocommit = True
        if not db.execute("SELECT pg_try_advisory_lock(%s, %s)", WORKER_LOCK).fetchone()[0]:
            return
        sellers = db.execute(
            """
            SELECT instance.seller_id
            FROM whatsapp_instances AS instance
            JOIN sellers AS seller ON seller.id = instance.seller_id
            LEFT JOIN management_groups AS group_link ON group_link.instance_id = instance.id
                AND group_link.archived_at IS NULL
            WHERE NOT instance.contact_webhook_paused AND instance.contact_webhook_next_attempt_at <= now()
                AND (
                    (seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                        AND instance.connection_status = 'connected' AND group_link.provider_group_id IS NOT NULL
                        AND (instance.contact_webhook_token_hash IS DISTINCT FROM %s
                            OR instance.qr_paired_at > instance.contact_webhook_configured_at))
                    OR (seller.status <> 'active' AND instance.contact_webhook_token_hash IS NOT NULL)
                )
            ORDER BY instance.contact_webhook_next_attempt_at, instance.seller_id LIMIT %s
            """,
            (hashlib.sha256(token.encode()).digest(), BATCH_SIZE),
        ).fetchall()
        for (seller_id,) in sellers:
            if stop.is_set():
                return
            try:
                with db.transaction():
                    apply_subscription(db, seller_id, token, automatic=True)
            except RuntimeError as error:
                db.execute(
                    "UPDATE whatsapp_instances SET contact_webhook_next_attempt_at = now() + interval '1 minute' "
                    "WHERE seller_id = %s",
                    (seller_id,),
                )
                logger.warning("Assinatura de mensagens pendente (%s).", error)


def main() -> None:
    parser = argparse.ArgumentParser(description="Configurar o webhook privado de uma instância do FollowUp")
    parser.add_argument("action", choices=("enable", "disable"))
    parser.add_argument("--seller-id", type=UUID, required=True)
    args = parser.parse_args()
    enabled = args.action == "enable"
    try:
        configure(args.seller_id, enabled=enabled)
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")
    except psycopg.Error as error:
        parser.exit(1, f"Falha ao consultar o vendedor ({type(error).__name__}).\n")
    print("Webhook habilitado." if enabled else "Webhook desabilitado.")


if __name__ == "__main__":
    main()
