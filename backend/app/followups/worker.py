import logging
from collections import Counter
from threading import Event

import psycopg

from app.followups.delivery import deliver
from app.followups.queue import claim_due


POLL_SECONDS = 5
logger = logging.getLogger("uvicorn.error").getChild("followups")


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
