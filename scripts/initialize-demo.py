"""Initialize the dedicated hosted demo database with a non-owner runtime role."""

import os
from pathlib import Path
from runpy import run_path
from uuid import UUID

import psycopg
from psycopg import sql


def main():
    root = Path(__file__).resolve().parents[1]
    migrate = run_path(str(root / "scripts/setup-local-db.py"))["migrate"]
    password = os.environ["APP_DATABASE_PASSWORD"]
    if not password:
        raise SystemExit("The application database password is missing")
    identities = [
        (UUID(os.environ["DEMO_SELLER_SUB"]), "senthil-stores", "seller"),
        (UUID(os.environ["DEMO_PARTNER_SUB"]), "murugan-provision", "partner"),
    ]
    admin = UUID(os.environ["DEMO_ADMIN_SUB"])
    tables = (
        "stores", "products", "inventory", "merchant_memberships", "platform_admins",
        "orders", "order_lines", "relay_attempts", "admin_export_log", "test_payments", "supplier_payables",
    )
    with psycopg.connect(os.environ["DATABASE_URL"], password=os.environ["DATABASE_PASSWORD"],
                         connect_timeout=10, autocommit=True) as db:
        if db.info.dbname != "kiranapulse":
            raise SystemExit("Initialize only the dedicated KiranaPulse database")
        migrate(db, root)
        with db.transaction():
            db.execute("SELECT pg_advisory_xact_lock(407210)")
            if not db.execute("SELECT 1 FROM pg_roles WHERE rolname = 'kp_app'").fetchone():
                db.execute("CREATE ROLE kp_app LOGIN")
            db.execute(sql.SQL("ALTER ROLE kp_app PASSWORD {}").format(sql.Literal(password)))
            db.execute("GRANT USAGE ON SCHEMA public TO kp_app")
            db.execute("GRANT USAGE ON SEQUENCE admin_export_log_id_seq TO kp_app")
            db.execute("GRANT INSERT ON admin_export_log TO kp_app")
            for table in tables:
                identifier = sql.Identifier(table)
                db.execute(sql.SQL("GRANT SELECT ON {} TO kp_app").format(identifier))
                db.execute(sql.SQL("DROP POLICY IF EXISTS kp_app_access ON {}").format(identifier))
                db.execute(sql.SQL(
                    "CREATE POLICY kp_app_access ON {} TO kp_app USING (true) WITH CHECK (true)"
                ).format(identifier))
            db.execute("GRANT UPDATE ON inventory TO kp_app")
            db.execute("GRANT INSERT, UPDATE ON orders, order_lines, relay_attempts, test_payments TO kp_app")
            db.execute("GRANT INSERT ON supplier_payables TO kp_app")
            for subject, slug, role in identities:
                db.execute(
                    """
                    INSERT INTO merchant_memberships (user_id, store_id, portal_role)
                    SELECT %s, id, %s FROM stores WHERE slug = %s
                    ON CONFLICT (user_id, store_id) DO UPDATE SET portal_role = EXCLUDED.portal_role
                    """, (subject, role, slug),
                )
            db.execute("INSERT INTO platform_admins (user_id) VALUES (%s) ON CONFLICT DO NOTHING", (admin,))
    print("Demo schema, limited runtime database role, and portal grants are ready.")


if __name__ == "__main__":
    main()
