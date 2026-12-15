import argparse
import logging
from threading import Event
from uuid import UUID

import psycopg

from app.contacts import subscription_repository
from app.contacts.evolution_subscription import apply_provider_subscription
from app.core.database import connect, try_worker_lock
from app.core.security import token_hash
from app.core.service_settings import initialize_contact_settings
from app.whatsapp import evolution


WORKER_LOCK = (67745, 6)
BATCH_SIZE = 10
logger = logging.getLogger(__name__)


def apply_subscription(db, seller_id: UUID, token: str | None, *, automatic: bool) -> None:
    row = subscription_repository.lock_target(db, seller_id)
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
    subscription_repository.mark_configured(
        db, seller_id, token_hash(token) if token else None, paused=not automatic and token is None,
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
        if not try_worker_lock(db, WORKER_LOCK):
            return
        sellers = subscription_repository.due_subscriptions(db, token_hash(token), BATCH_SIZE)
        for seller_id in sellers:
            if stop.is_set():
                return
            try:
                with db.transaction():
                    apply_subscription(db, seller_id, token, automatic=True)
            except RuntimeError as error:
                subscription_repository.defer_subscription(db, seller_id)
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
