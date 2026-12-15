import logging
import os
from secrets import token_hex

from app.core import settings_repository
from app.core.database import connect


MAX_TEST_FOLLOWUP_MINUTES = 2147483647
logger = logging.getLogger(__name__)


def read_legacy_test_delay() -> int | None:
    value = os.getenv("FOLLOWUP_TEST_FOLLOWUP_MINUTES", "").strip()
    if not value:
        return None
    if value.isascii() and value.isdecimal() and len(value) <= 10:
        minutes = int(value)
        if 1 <= minutes <= MAX_TEST_FOLLOWUP_MINUTES:
            return minutes
    logger.warning("Prazo de teste antigo inválido. Usando o prazo padrão do FollowUp.")
    return None


def initialize_contact_settings() -> str:
    with connect() as db:
        current = settings_repository.webhook_token(db)
        if current is not None:
            return current
        return settings_repository.initialize(db, token_hex(32), read_legacy_test_delay())
