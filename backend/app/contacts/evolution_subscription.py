import os
from urllib.parse import quote

from app.core.security import token_hash
from app.whatsapp import evolution


COMPOSE_CALLBACK = "http://backend:8000/internal/v1/webhooks/evolution"
RENDER_CALLBACK = "http://127.0.0.1:8000/internal/v1/webhooks/evolution"
CALLBACK_URL = os.getenv("FOLLOWUP_EVOLUTION_WEBHOOK_URL", COMPOSE_CALLBACK)
CALLBACK_HEADER = "X-FollowUp-Webhook-Token"
CONTACT_EVENTS = ["MESSAGES_UPSERT"]


def subscription_hash(token: str) -> bytes:
    if CALLBACK_URL == COMPOSE_CALLBACK:
        return token_hash(token)
    return token_hash(f"{CALLBACK_URL}\n{token}")


def apply_provider_subscription(instance: str, token: str | None) -> None:
    enabled = token is not None
    instance_path = quote(instance, safe="")
    find_path = f"/webhook/find/{instance_path}"
    current = evolution.request(find_path, missing_allowed=True)
    if current is not None:
        if not isinstance(current, dict) or current.get("url") not in (CALLBACK_URL, COMPOSE_CALLBACK, RENDER_CALLBACK):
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
