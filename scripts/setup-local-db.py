"""Create the local KiranaPulse database, then apply the catalogue schema and seed."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")
    settings = conninfo_to_dict(os.environ["DATABASE_URL"])
    if settings.get("host") not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("This script requires a local PostgreSQL server.")
    if settings.get("dbname") != "kiranapulse":
        raise SystemExit("Use the dedicated kiranapulse database for local setup.")
    password = os.getenv("DATABASE_PASSWORD")
    if not password or password == "REPLACE_WITH_LOCAL_POSTGRES_PASSWORD":
        raise SystemExit("Set DATABASE_PASSWORD in the local .env file first.")
    settings.update(password=password, connect_timeout=5)

    try:
        with psycopg.connect(**{**settings, "dbname": "postgres"}, autocommit=True) as admin:
            exists = admin.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", ("kiranapulse",)
            ).fetchone()
            if not exists:
                admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier("kiranapulse")))

        with psycopg.connect(**settings, autocommit=True) as database:
            database.execute("""
                CREATE TABLE IF NOT EXISTS local_schema_migrations (
                    filename text PRIMARY KEY
                )
                """)
            for migration in sorted((root / "supabase/migrations").glob("*.sql")):
                with database.transaction():
                    database.execute("LOCK TABLE local_schema_migrations IN EXCLUSIVE MODE")
                    applied = database.execute(
                        "SELECT 1 FROM local_schema_migrations WHERE filename = %s",
                        (migration.name,),
                    ).fetchone()
                    if not applied:
                        database.execute(migration.read_text(encoding="utf-8"))
                        database.execute(
                            "INSERT INTO local_schema_migrations VALUES (%s)", (migration.name,)
                        )
            database.execute((root / "supabase/seed.sql").read_text(encoding="utf-8"))
    except psycopg.OperationalError:
        raise SystemExit("PostgreSQL connection failed. Check the server, user, port, and password.")
    print("KiranaPulse catalogue schema and demo data are ready.")


if __name__ == "__main__":
    main()
