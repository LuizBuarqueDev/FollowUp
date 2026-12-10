import psycopg


def connect() -> psycopg.Connection:
    return psycopg.connect(
        connect_timeout=3,
        options="-c statement_timeout=12000 -c lock_timeout=10000",
    )
