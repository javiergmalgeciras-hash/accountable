from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from backend.app import database
from backend.app.main import app

if TYPE_CHECKING:
    from backend.tests.postgres_support import PostgresHarness

_ROOT = Path(__file__).resolve().parents[2]


def _process_environment(app_url: str, migration_url: str) -> dict[str, str]:
    environment = {
        key: os.environ[key]
        for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATHEXT")
        if key in os.environ
    }
    environment["PYTHONPATH"] = str(_ROOT)
    environment["DATABASE_URL"] = app_url
    environment["MIGRATION_DATABASE_URL"] = migration_url
    return environment


def test_migration_failure_prevents_readiness_without_postgres(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_migration() -> None:
        raise RuntimeError("synthetic migration failure")

    monkeypatch.setattr("backend.app.main.upgrade_database", fail_migration)
    with (
        pytest.raises(RuntimeError, match="synthetic migration failure"),
        TestClient(app),
    ):
        raise AssertionError("Una migración fallida no debe exponer health/readiness.")


def test_migration_children_use_only_disposable_database_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://prod:secret@remote/db")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql://prod:secret@remote/db")
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "synthetic-secret")
    app_url = "postgresql+psycopg://pilates_app:test@127.0.0.1/pilates_test"
    migration_url = "postgresql+psycopg://pilates_migrator:test@127.0.0.1/pilates_test"
    environment = _process_environment(app_url, migration_url)

    assert environment["DATABASE_URL"] == app_url
    assert environment["MIGRATION_DATABASE_URL"] == migration_url
    assert "SUPABASE_URL" not in environment
    assert "SUPABASE_SECRET_KEY" not in environment


def test_migrations_upgrade_a_fresh_postgres_database_to_head(
    postgres_clean: PostgresHarness,
) -> None:
    database.upgrade_database()
    engine = create_engine(postgres_clean.admin_url)
    try:
        with engine.connect() as connection:
            state = connection.execute(
                text(
                    """
                    SELECT version_num, c.relrowsecurity, c.relforcerowsecurity,
                           pg_get_userbyid(c.relowner) AS owner,
                           has_table_privilege('pilates_migrator', c.oid, 'SELECT')
                               AS migrator_can_read,
                           has_table_privilege('pilates_migrator', c.oid, 'UPDATE')
                               AS migrator_can_update,
                           has_table_privilege('anon', c.oid, 'SELECT') AS anon_can_read,
                           has_table_privilege('authenticated', c.oid, 'SELECT')
                               AS authenticated_can_read,
                           has_table_privilege('pilates_app', c.oid, 'SELECT')
                               AS app_can_read
                    FROM public.alembic_version AS v
                    JOIN pg_catalog.pg_class AS c
                      ON c.oid = 'public.alembic_version'::regclass
                    """
                )
            ).one()

        assert state.version_num == "0008_alembic_version_rls"
        assert state.relrowsecurity is True
        assert state.relforcerowsecurity is False
        assert state.owner == "pilates_migrator"
        assert state.migrator_can_read is True
        assert state.migrator_can_update is True
        assert state.anon_can_read is False
        assert state.authenticated_can_read is False
        assert state.app_can_read is False
    finally:
        engine.dispose()

    migration_engine = create_engine(postgres_clean.migration_url)
    try:
        with migration_engine.connect() as connection, connection.begin():
            assert (
                connection.execute(text("SELECT current_user")).scalar_one()
                == "pilates_migrator"
            )
            connection.execute(
                text("UPDATE public.alembic_version SET version_num = version_num")
            )
    finally:
        migration_engine.dispose()

    app_engine = create_engine(postgres_clean.app_url)
    try:
        with app_engine.connect() as connection:
            transaction = connection.begin()
            connection.exec_driver_sql("SET LOCAL ROLE authenticated")
            try:
                with pytest.raises(DBAPIError) as error:
                    connection.execute(
                        text("SELECT version_num FROM public.alembic_version")
                    )
            finally:
                transaction.rollback()
        assert getattr(error.value.orig, "sqlstate", None) == "42501"
    finally:
        app_engine.dispose()


def test_simultaneous_startups_serialize_migrations_with_advisory_lock(
    postgres_clean: PostgresHarness,
) -> None:
    harness = postgres_clean
    script = "from backend.app.database import upgrade_database; upgrade_database()"
    environment = _process_environment(harness.app_url, harness.migration_url)
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", script],
            cwd=_ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(2)
    ]
    results = []
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(process.communicate, timeout=90)
                for process in processes
            ]
            for process, future in zip(processes, futures, strict=True):
                stdout, stderr = future.result()
                results.append((process.returncode, stdout, stderr))
    except subprocess.TimeoutExpired:
        for process in processes:
            process.kill()
        for process in processes:
            process.communicate()
        raise

    failures = [result for result in results if result[0] != 0]
    assert not failures, "Concurrent Alembic startup failed: " + "\n".join(
        stderr for _, _, stderr in failures
    )

    engine = create_engine(harness.admin_url)
    try:
        with engine.connect() as connection:
            assert (
                connection.execute(
                    text("SELECT version_num FROM public.alembic_version")
                ).scalar_one()
                == "0008_alembic_version_rls"
            )
    finally:
        engine.dispose()


def test_migration_lock_timeout_fails_instead_of_marking_service_ready(
    postgres_clean: PostgresHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = postgres_clean
    engine = create_engine(harness.admin_url)
    lock_connection = engine.connect()
    try:
        lock_connection.execute(
            text("SELECT pg_advisory_lock(:key)"),
            {"key": database._ADVISORY_LOCK_KEY},
        )
        lock_connection.commit()
        monkeypatch.setattr(database, "_MIGRATION_LOCK_TIMEOUT", 0.15)
        with pytest.raises(TimeoutError, match="lock de migración"):
            database.upgrade_database()
    finally:
        if not lock_connection.closed:
            lock_connection.execute(
                text("SELECT pg_advisory_unlock(:key)"),
                {"key": database._ADVISORY_LOCK_KEY},
            )
            lock_connection.commit()
            lock_connection.close()
        engine.dispose()


def test_startup_migration_failure_prevents_health_readiness(
    postgres_clean: PostgresHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = postgres_clean
    unavailable_url = make_url(harness.migration_url).set(port=1)
    monkeypatch.setenv(
        "MIGRATION_DATABASE_URL",
        unavailable_url.render_as_string(hide_password=False),
    )

    with pytest.raises(SQLAlchemyError), TestClient(app) as client:
        client.get("/api/health")
