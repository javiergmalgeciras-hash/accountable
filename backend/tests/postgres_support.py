"""Disposable PostgreSQL fixtures for migration and RLS integration tests.

These tests deliberately use a dedicated, loopback-only database. They never
load a dotenv file and refuse URLs that could point at a hosted database.
"""

from __future__ import annotations

import os
import re
import secrets
from collections.abc import Generator
from dataclasses import dataclass

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

TEST_DATABASE_URL_ENV = "PILATES_TEST_POSTGRES_URL"
TEST_DATABASE_NAME_PATTERN = re.compile(
    r"(?:^|[_-])(?:test|testing|ci)(?:[_-]|$)", re.IGNORECASE
)
TEST_ROLES = ("pilates_app", "authenticated", "anon", "pilates_migrator")


@dataclass(frozen=True)
class PostgresHarness:
    """Connection details for one disposable PostgreSQL test database."""

    admin_url: str
    app_url: str
    migration_url: str


def _psycopg_url(value: str) -> URL:
    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError(f"{TEST_DATABASE_URL_ENV} debe usar PostgreSQL con psycopg.")
    return url


def validate_test_database_url(value: str) -> URL:
    """Validate the test-only URL before any destructive database operation."""

    url = _psycopg_url(value)
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError(f"{TEST_DATABASE_URL_ENV} solo puede apuntar a loopback.")
    if not url.database or not TEST_DATABASE_NAME_PATTERN.search(url.database):
        raise ValueError(
            f"{TEST_DATABASE_URL_ENV} debe usar una base cuyo nombre identifique test o CI."
        )
    return url


def role_url(base_url: URL, username: str, password: str) -> str:
    return base_url.set(username=username, password=password).render_as_string(
        hide_password=False
    )


def _role_exists(connection, role_name: str) -> bool:
    return bool(
        connection.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :name)"),
            {"name": role_name},
        ).scalar_one()
    )


def reset_postgres_database(admin_url: str, app_url: str, migration_url: str) -> None:
    """Recreate the minimal Auth schema and roles, then leave public empty."""

    engine = create_engine(admin_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            for role_name in TEST_ROLES:
                if _role_exists(connection, role_name):
                    connection.exec_driver_sql(f'DROP OWNED BY "{role_name}" CASCADE')
            connection.exec_driver_sql("DROP SCHEMA IF EXISTS auth CASCADE")
            connection.exec_driver_sql("DROP SCHEMA IF EXISTS public CASCADE")
            for role_name in TEST_ROLES:
                if _role_exists(connection, role_name):
                    connection.exec_driver_sql(f'DROP ROLE "{role_name}"')

            app_password = make_url(app_url).password
            migration_password = make_url(migration_url).password
            if not app_password or not migration_password:
                raise ValueError(
                    "Las credenciales PostgreSQL de prueba deben estar completas."
                )

            connection.exec_driver_sql(
                "CREATE ROLE authenticated NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS"
            )
            connection.exec_driver_sql(
                "CREATE ROLE anon NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS"
            )
            connection.exec_driver_sql(
                "CREATE ROLE pilates_app LOGIN NOSUPERUSER NOCREATEDB "
                f"NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD '{app_password}'"
            )
            connection.exec_driver_sql(
                "CREATE ROLE pilates_migrator LOGIN NOSUPERUSER NOCREATEDB "
                f"NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD '{migration_password}'"
            )
            connection.exec_driver_sql("GRANT authenticated TO pilates_app")
            database_name = connection.dialect.identifier_preparer.quote(
                connection.execute(text("SELECT current_database()")).scalar_one()
            )
            connection.exec_driver_sql(
                f"GRANT CONNECT ON DATABASE {database_name} TO pilates_app"
            )
            connection.exec_driver_sql(
                f"GRANT CONNECT ON DATABASE {database_name} TO pilates_migrator"
            )
            connection.exec_driver_sql(
                "CREATE SCHEMA public AUTHORIZATION pilates_migrator"
            )
            connection.exec_driver_sql("CREATE SCHEMA auth AUTHORIZATION CURRENT_USER")
            connection.exec_driver_sql(
                """
                CREATE FUNCTION auth.uid() RETURNS uuid
                LANGUAGE sql STABLE
                AS $$
                    SELECT NULLIF(
                        current_setting('request.jwt.claims', true)::jsonb ->> 'sub',
                        ''
                    )::uuid
                $$
                """
            )
            connection.exec_driver_sql("REVOKE ALL ON SCHEMA auth FROM PUBLIC")
            connection.exec_driver_sql("GRANT USAGE ON SCHEMA auth TO authenticated")
            connection.exec_driver_sql("GRANT USAGE ON SCHEMA auth TO pilates_migrator")
            connection.exec_driver_sql("REVOKE ALL ON FUNCTION auth.uid() FROM PUBLIC")
            connection.exec_driver_sql(
                "GRANT EXECUTE ON FUNCTION auth.uid() TO authenticated"
            )
            connection.exec_driver_sql(
                "GRANT EXECUTE ON FUNCTION auth.uid() TO pilates_migrator"
            )
    finally:
        engine.dispose()


def cleanup_postgres_database(admin_url: str) -> None:
    """Remove test schemas and cluster roles after the session finishes."""

    engine = create_engine(admin_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP SCHEMA IF EXISTS auth CASCADE")
            for role_name in TEST_ROLES:
                if _role_exists(connection, role_name):
                    connection.exec_driver_sql(f'DROP OWNED BY "{role_name}" CASCADE')
            connection.exec_driver_sql("DROP SCHEMA IF EXISTS public CASCADE")
            for role_name in TEST_ROLES:
                if _role_exists(connection, role_name):
                    connection.exec_driver_sql(f'DROP ROLE "{role_name}"')
            connection.exec_driver_sql(
                "CREATE SCHEMA public AUTHORIZATION CURRENT_USER"
            )
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def postgres_harness() -> Generator[PostgresHarness, None, None]:
    raw_url = os.environ.get(TEST_DATABASE_URL_ENV)
    if not raw_url:
        raise pytest.skip.Exception(
            msg=f"Define {TEST_DATABASE_URL_ENV} para ejecutar PostgreSQL efímero.",
            allow_module_level=False,
        )

    admin_url = validate_test_database_url(raw_url)
    app_password = secrets.token_urlsafe(24)
    migration_password = secrets.token_urlsafe(24)
    app_url = role_url(admin_url, "pilates_app", app_password)
    migration_url = role_url(admin_url, "pilates_migrator", migration_password)
    harness = PostgresHarness(
        admin_url=admin_url.render_as_string(hide_password=False),
        app_url=app_url,
        migration_url=migration_url,
    )
    try:
        reset_postgres_database(
            harness.admin_url, harness.app_url, harness.migration_url
        )
        yield harness
    finally:
        from backend.app import database

        if database._engine is not None:
            database._engine.dispose()
            database._engine = None
            database._engine_url = None
        cleanup_postgres_database(harness.admin_url)


@pytest.fixture
def postgres_clean(
    postgres_harness: PostgresHarness, monkeypatch: pytest.MonkeyPatch
) -> PostgresHarness:
    """Reset the disposable database to an empty schema for a migration test."""

    from backend.app import database

    if database._engine is not None:
        database._engine.dispose()
        database._engine = None
        database._engine_url = None
    reset_postgres_database(
        postgres_harness.admin_url,
        postgres_harness.app_url,
        postgres_harness.migration_url,
    )
    monkeypatch.setenv("DATABASE_URL", postgres_harness.app_url)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", postgres_harness.migration_url)
    monkeypatch.delenv("PILATES_DATABASE_URL", raising=False)
    return postgres_harness


@pytest.fixture
def postgres_migrated(postgres_clean: PostgresHarness) -> PostgresHarness:
    """Apply the complete Alembic chain with the dedicated test DDL role."""

    from backend.app.database import upgrade_database

    upgrade_database()
    return postgres_clean
