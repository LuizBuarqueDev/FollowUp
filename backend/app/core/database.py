import os

import psycopg

APP_WORK_CHANNEL = "followup_management_groups"


def connect() -> psycopg.Connection:
    return psycopg.connect(
        os.getenv("FOLLOWUP_DATABASE_URL", ""),
        connect_timeout=3,
        options="-c statement_timeout=12000 -c lock_timeout=10000",
    )


def notify_work(db: psycopg.Connection) -> None:
    db.execute("SELECT pg_notify(%s, '')", (APP_WORK_CHANNEL,))


def try_worker_lock(db: psycopg.Connection, lock: tuple[int, int]) -> bool:
    return db.execute("SELECT pg_try_advisory_lock(%s, %s)", lock).fetchone()[0]


def check_available() -> None:
    with psycopg.connect(
        os.getenv("FOLLOWUP_DATABASE_URL", ""), connect_timeout=2, options="-c statement_timeout=2000",
    ) as db:
        db.execute("SELECT 1")
