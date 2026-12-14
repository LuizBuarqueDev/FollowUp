import logging
from contextlib import closing
from threading import Event

import psycopg
from psycopg import sql

from app import contact_receipts, contact_webhook, management_groups
from app.database import APP_WORK_CHANNEL, connect

RESUME_INTERVAL_SECONDS = 5
logger = logging.getLogger(__name__)


def process_pending(stop: Event, token: str) -> None:
    if stop.is_set():
        return
    try:
        management_groups.run(stop=stop)
    except Exception as error:
        logger.error("Falha ao processar grupos pendentes (%s)", type(error).__name__)
    try:
        contact_receipts.run(stop)
    except Exception as error:
        logger.error("Falha ao processar confirmações de contato (%s)", type(error).__name__)
    try:
        contact_webhook.run(stop, token)
    except Exception as error:
        logger.error("Falha ao configurar assinaturas de mensagens (%s)", type(error).__name__)


def serve_group_jobs(stop: Event, token: str) -> None:
    while not stop.is_set():
        try:
            with connect() as listener:
                listener.autocommit = True
                listener.execute(sql.SQL("LISTEN {}").format(sql.Identifier(APP_WORK_CHANNEL)))
                while not stop.is_set():
                    process_pending(stop, token)
                    if stop.is_set():
                        break
                    with closing(listener.notifies(timeout=RESUME_INTERVAL_SECONDS, stop_after=1)) as notifications:
                        next(notifications, None)
        except psycopg.Error as error:
            logger.warning("Notificações de grupos indisponíveis (%s)", type(error).__name__)
            process_pending(stop, token)
            stop.wait(RESUME_INTERVAL_SECONDS)
