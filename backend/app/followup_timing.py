import os

MINUTES_PER_DAY = 24 * 60


def followup_delay_minutes(db) -> int:
    test_value = os.getenv("FOLLOWUP_TEST_FOLLOWUP_MINUTES", "").strip()
    if test_value:
        try:
            minutes = int(test_value)
        except ValueError:
            raise RuntimeError("FOLLOWUP_TEST_FOLLOWUP_MINUTES must be a positive integer") from None
        if minutes < 1:
            raise RuntimeError("FOLLOWUP_TEST_FOLLOWUP_MINUTES must be a positive integer")
        return minutes
    days = db.execute("SELECT default_followup_days FROM global_settings WHERE singleton").fetchone()[0]
    return days * MINUTES_PER_DAY


def followup_delay_label(minutes: int) -> str:
    days, remainder = divmod(minutes, MINUTES_PER_DAY)
    if remainder == 0:
        return f"{days} {'dia' if days == 1 else 'dias'}"
    return f"{minutes} {'minuto' if minutes == 1 else 'minutos'}"
