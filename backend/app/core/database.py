import os

import psycopg

APP_WORK_CHANNEL = "followup_management_groups"


def connect() -> psycopg.Connection:
    return _connect(connect_timeout=3, statement_timeout=12000, lock_timeout=10000)


def _connect(
    *, connect_timeout: int, statement_timeout: int, lock_timeout: int | None = None,
) -> psycopg.Connection:
    settings = [f"statement_timeout={statement_timeout}"]
    if lock_timeout is not None:
        settings.append(f"lock_timeout={lock_timeout}")

    url = os.getenv("FOLLOWUP_DATABASE_URL")
    if not url:
        return psycopg.connect(
            connect_timeout=connect_timeout,
            options=" ".join(f"-c {setting}" for setting in settings),
        )

    db = psycopg.connect(url, connect_timeout=connect_timeout, gssencmode="disable", autocommit=True)
    try:
        # A session pooler may discard timeouts sent in the startup packet.
        db.execute("; ".join(f"SET {setting}" for setting in settings))
        db.autocommit = False
        return db
    except BaseException:
        db.close()
        raise


def notify_work(db: psycopg.Connection) -> None:
    db.execute("SELECT pg_notify(%s, '')", (APP_WORK_CHANNEL,))


def try_worker_lock(db: psycopg.Connection, lock: tuple[int, int]) -> bool:
    return db.execute("SELECT pg_try_advisory_lock(%s, %s)", lock).fetchone()[0]


def check_available() -> None:
    with _connect(connect_timeout=2, statement_timeout=2000) as db:
        db.execute("SELECT 1")
