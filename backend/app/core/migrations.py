from pathlib import Path

from app.core.database import connect


def main() -> None:
    migrations = Path(__file__).resolve().parents[2] / "migrations"
    with connect() as connection:
        connection.execute("SELECT pg_advisory_xact_lock(67745, 1)")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        applied = {row[0] for row in connection.execute("SELECT version FROM schema_migrations")}
        for migration in sorted(migrations.glob("*.sql")):
            if migration.name in applied:
                continue
            connection.execute(migration.read_text(encoding="utf-8"), prepare=False)
            connection.execute(
                "INSERT INTO schema_migrations (version) VALUES (%s)",
                (migration.name,),
            )


if __name__ == "__main__":
    main()
