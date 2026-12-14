import argparse

from app.core.database import connect
from app.core.service_settings import MAX_TEST_FOLLOWUP_MINUTES, initialize_contact_settings

MINUTES_PER_DAY = 24 * 60


def followup_delay_minutes(db) -> int:
    days, test_minutes = db.execute(
        "SELECT global_settings.default_followup_days, contact_service_settings.test_followup_minutes "
        "FROM global_settings LEFT JOIN contact_service_settings USING (singleton) WHERE global_settings.singleton"
    ).fetchone()
    return test_minutes if test_minutes is not None else days * MINUTES_PER_DAY


def followup_delay_label(minutes: int) -> str:
    days, remainder = divmod(minutes, MINUTES_PER_DAY)
    if remainder == 0:
        return f"{days} {'dia' if days == 1 else 'dias'}"
    return f"{minutes} {'minuto' if minutes == 1 else 'minutos'}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ajustar o prazo dos novos acompanhamentos de teste")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--test-minutes", type=int)
    mode.add_argument("--use-default", action="store_true")
    args = parser.parse_args()
    if args.test_minutes is not None and not 1 <= args.test_minutes <= MAX_TEST_FOLLOWUP_MINUTES:
        parser.error("Informe um prazo de teste positivo compatível com o PostgreSQL.")
    initialize_contact_settings()
    with connect() as db:
        db.execute("UPDATE contact_service_settings SET test_followup_minutes = %s WHERE singleton", (args.test_minutes,))
        delay = followup_delay_minutes(db)
    print(f"Prazo dos novos acompanhamentos: {followup_delay_label(delay)}.")


if __name__ == "__main__":
    main()
