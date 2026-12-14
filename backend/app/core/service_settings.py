import logging
import os
from secrets import token_hex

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
        current = db.execute("SELECT webhook_token FROM contact_service_settings WHERE singleton").fetchone()
        if current is not None:
            return current[0]
        db.execute(
            "INSERT INTO contact_service_settings (webhook_token, test_followup_minutes) VALUES (%s, %s) "
            "ON CONFLICT (singleton) DO NOTHING",
            (token_hex(32), read_legacy_test_delay()),
        )
        return db.execute("SELECT webhook_token FROM contact_service_settings WHERE singleton").fetchone()[0]
