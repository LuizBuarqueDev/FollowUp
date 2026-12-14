import argparse
from urllib.parse import quote
from uuid import UUID

import psycopg

from app import evolution
from app.config import evolution_webhook_token
from app.database import connect


CALLBACK_URL = "http://backend:8000/internal/v1/webhooks/evolution"
CALLBACK_HEADER = "X-FollowUp-Webhook-Token"
CONTACT_EVENTS = ["MESSAGES_UPSERT"]


def configure(seller_id: UUID, *, enabled: bool) -> None:
    token = evolution_webhook_token() if enabled else None
    if enabled and token is None:
        raise RuntimeError("Configure FOLLOWUP_EVOLUTION_WEBHOOK_TOKEN no backend antes de habilitar.")

    with connect() as db:
        row = db.execute(
            """
            SELECT instance.provider_instance_key, seller.status, instance.connection_status,
                seller.phone_e164, group_link.provider_group_id
            FROM whatsapp_instances AS instance
            JOIN sellers AS seller ON seller.id = instance.seller_id
            LEFT JOIN management_groups AS group_link ON group_link.instance_id = instance.id
                AND group_link.archived_at IS NULL
            WHERE seller.id = %s
            """,
            (seller_id,),
        ).fetchone()
    if row is None:
        raise RuntimeError("Este vendedor ainda não tem uma instância do WhatsApp.")

    instance, status, connection_status, phone, group_id = row
    if enabled:
        if status != "active" or connection_status != "connected" or not phone or not group_id:
            raise RuntimeError("O vendedor precisa estar ativo, com WhatsApp conectado e grupo vinculado.")
        if evolution.owner_phone(instance) != phone:
            raise RuntimeError("O titular conectado no Evolution diverge do vendedor cadastrado.")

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
    configured = evolution.request(find_path)
    if (
        not isinstance(configured, dict)
        or configured.get("url") != CALLBACK_URL
        or configured.get("enabled") is not enabled
        or configured.get("events") != events
        or configured.get("headers") != headers
        or configured.get("webhookByEvents") is not False
        or configured.get("webhookBase64") is not False
    ):
        raise RuntimeError("O Evolution retornou uma configuração diferente da solicitada.")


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
