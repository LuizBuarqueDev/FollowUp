import logging
from threading import Event

import psycopg
from redis.exceptions import RedisError

from app.core.database import connect, try_worker_lock
from app.retention import repository
from app.sellers.repository import lock_status
from app.whatsapp import evolution, qr_cache


BATCH_SIZE = 10
RETENTION_SECONDS = 15
WORKER_LOCK = (67745, 7)
logger = logging.getLogger("uvicorn.error").getChild("retention")


def process_retention(stop: Event) -> None:
    with connect() as db:
        db.autocommit = True
        if not try_worker_lock(db, WORKER_LOCK):
            return

        for seller_id in repository.seller_cleanup_candidates(db, BATCH_SIZE):
            if stop.is_set():
                return
            try:
                with db.transaction():
                    target = repository.lock_seller_cleanup(db, seller_id)
                    if target is not None:
                        delete_account, key = target
                        if key is not None:
                            evolution.delete_instance(key)
                            qr_cache.forget_qr(key)
                        repository.clear_seller_whatsapp(db, seller_id, delete_account=delete_account)
            except (evolution.EvolutionUnavailable, RedisError) as error:
                logger.warning("Limpeza da instância pendente (%s).", type(error).__name__)

        for customer_id, seller_id in repository.finished_customers(db, BATCH_SIZE):
            if stop.is_set():
                return
            with db.transaction():
                if lock_status(db, seller_id) is not None:
                    repository.remove_finished_customer(db, seller_id, customer_id)

        for group_id, seller_id in repository.retired_groups(db, BATCH_SIZE):
            if stop.is_set():
                return
            with db.transaction():
                if lock_status(db, seller_id) is not None:
                    repository.remove_retired_group(db, seller_id, group_id)

        repository.expire_unlinked_events(db, BATCH_SIZE * 10)


def serve_retention(stop: Event) -> None:
    while not stop.is_set():
        try:
            process_retention(stop)
        except psycopg.Error as error:
            logger.warning("Limpeza de dados pendente (%s).", type(error).__name__)
        stop.wait(RETENTION_SECONDS)
