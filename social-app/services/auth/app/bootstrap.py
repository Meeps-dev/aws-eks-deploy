"""Initialize the cloud database and dedicated application role."""

import asyncio
import hashlib
import hmac
import re
import secrets
import sys
from base64 import b64encode
from pathlib import Path

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import create_async_engine

APP_ROLE = "meeps_auth_app"
MASTER_ROLE = "meeps_admin"
DATABASE = "social_auth"

MASTER_SECRETS_DIR = Path("/mnt/bootstrap-secrets")


def build_admin_url(app_url: URL, secret_dir: Path) -> URL:
    if (
        app_url.username != APP_ROLE
        or app_url.database != DATABASE
        or not app_url.password
        or app_url.query
    ):
        raise RuntimeError("Invalid application database configuration")

    username = (secret_dir / "username").read_text().strip()
    password = (secret_dir / "password").read_text().strip()

    if username != MASTER_ROLE or not password:
        raise RuntimeError("Invalid bootstrap credentials")

    return app_url.set(username=username, password=password)


def scram_verifier(password: str) -> str:
    """Generate a PostgreSQL SCRAM-SHA-256 password verifier."""

    if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", password):
        raise ValueError("Application password must be a strong URL-safe value")

    salt = secrets.token_bytes(16)

    salted = hashlib.pbkdf2_hmac(
        "sha256", password.encode("ascii"), salt, 4096
    )

    client_key = hmac.digest(salted, b"Client Key", "sha256")
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.digest(salted, b"Server Key", "sha256")

    def encode(value: bytes) -> str:
        return b64encode(value).decode("ascii")

    return (
        f"SCRAM-SHA-256$4096:{encode(salt)}"
        f"${encode(stored_key)}:{encode(server_key)}"
    )


async def bootstrap() -> None:
    from app.config import get_settings

    config = get_settings()

    if config.environment in {"local", "test"}:
        raise RuntimeError("Bootstrap is restricted to cloud environments")

    from app import models  # noqa: F401
    from app.database import Base, database_connect_args

    app_url = make_url(config.database_url)
    admin_url = build_admin_url(app_url, MASTER_SECRETS_DIR)
    verifier = scram_verifier(app_url.password or "")

    admin_engine = create_async_engine(
        admin_url,
        echo=False,
        hide_parameters=True,
        connect_args=database_connect_args(config),
    )

    try:
        async with admin_engine.begin() as conn:
            await conn.exec_driver_sql(
                "SELECT pg_advisory_xact_lock("
                "hashtext('meeps-auth-bootstrap')::bigint)"
            )

            await conn.exec_driver_sql(
                "SET LOCAL search_path TO public"
            )

            await conn.run_sync(Base.metadata.create_all)

            await conn.exec_driver_sql("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_roles
                        WHERE rolname = 'meeps_auth_app'
                    ) THEN
                        CREATE ROLE meeps_auth_app LOGIN NOINHERIT;
                    ELSIF EXISTS (
                        SELECT 1 FROM pg_roles r
                        WHERE r.rolname = 'meeps_auth_app'
                        AND (
                            r.rolsuper OR r.rolcreatedb
                            OR r.rolcreaterole OR r.rolreplication
                            OR r.rolbypassrls OR r.rolinherit
                            OR NOT r.rolcanlogin
                            OR EXISTS (
                                SELECT 1 FROM pg_auth_members
                                WHERE member = r.oid
                            )
                        )
                    ) THEN
                        RAISE EXCEPTION 'Unexpected application role privileges';
                    END IF;
                END $$;
            """)

            await conn.exec_driver_sql(
                f"ALTER ROLE meeps_auth_app PASSWORD '{verifier}'"
            )

            statements = [
                "REVOKE TEMPORARY ON DATABASE social_auth FROM PUBLIC",
                "REVOKE CREATE ON SCHEMA public FROM PUBLIC",
                "REVOKE ALL ON DATABASE social_auth FROM meeps_auth_app",
                "REVOKE ALL ON SCHEMA public FROM meeps_auth_app",
                "REVOKE ALL ON TABLE public.users FROM meeps_auth_app",
                "GRANT CONNECT ON DATABASE social_auth TO meeps_auth_app",
                "GRANT USAGE ON SCHEMA public TO meeps_auth_app",
                "GRANT SELECT, INSERT ON TABLE public.users TO meeps_auth_app",
            ]

            for statement in statements:
                await conn.exec_driver_sql(statement)

        print("Auth database bootstrap completed successfully")

    finally:
        await admin_engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(bootstrap())
    except Exception as exc:
        print(
            f"Database bootstrap failed: {type(exc).__name__}",
            file=sys.stderr,
        )
        sys.exit(1)
