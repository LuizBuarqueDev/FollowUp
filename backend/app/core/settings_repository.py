from psycopg import Connection


def webhook_token(db: Connection) -> str | None:
    row = db.execute("SELECT webhook_token FROM contact_service_settings WHERE singleton").fetchone()
    return row[0] if row else None


def initialize(db: Connection, token: str, test_minutes: int | None) -> str:
    db.execute(
        "INSERT INTO contact_service_settings (webhook_token, test_followup_minutes) VALUES (%s, %s) "
        "ON CONFLICT (singleton) DO NOTHING",
        (token, test_minutes),
    )
    current = webhook_token(db)
    if current is None:
        raise RuntimeError("Missing contact service settings after initialization")
    return current


def followup_delays(db: Connection) -> tuple[int, int | None]:
    return db.execute(
        "SELECT global_settings.default_followup_days, contact_service_settings.test_followup_minutes "
        "FROM global_settings LEFT JOIN contact_service_settings USING (singleton) WHERE global_settings.singleton"
    ).fetchone()


def set_test_minutes(db: Connection, minutes: int | None) -> None:
    db.execute("UPDATE contact_service_settings SET test_followup_minutes = %s WHERE singleton", (minutes,))
