import logging
from contextlib import closing
from threading import Event

import psycopg
from psycopg import sql

from app import management_groups
from app.database import connect

GROUP_NOTIFICATION_CHANNEL = "followup_management_groups"
RESUME_INTERVAL_SECONDS = 5
logger = logging.getLogger(__name__)


def process_pending(stop: Event) -> None:
    if stop.is_set():
        return
    try:
        management_groups.run(stop=stop)
    except Exception as error:
        logger.error("Falha ao processar grupos pendentes (%s)", type(error).__name__)


def serve_group_jobs(stop: Event) -> None:
    while not stop.is_set():
        try:
            with connect() as listener:
                listener.autocommit = True
                listener.execute(sql.SQL("LISTEN {}").format(sql.Identifier(GROUP_NOTIFICATION_CHANNEL)))
                while not stop.is_set():
                    process_pending(stop)
                    if stop.is_set():
                        break
                    with closing(listener.notifies(timeout=RESUME_INTERVAL_SECONDS, stop_after=1)) as notifications:
                        next(notifications, None)
        except psycopg.Error as error:
            logger.warning("Notificações de grupos indisponíveis (%s)", type(error).__name__)
            process_pending(stop)
            stop.wait(RESUME_INTERVAL_SECONDS)
