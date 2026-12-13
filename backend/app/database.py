import psycopg

APP_WORK_CHANNEL = "followup_management_groups"


def connect() -> psycopg.Connection:
    return psycopg.connect(
        connect_timeout=3,
        options="-c statement_timeout=12000 -c lock_timeout=10000",
    )
