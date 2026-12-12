from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from threading import Barrier
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import create_engine, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError

from backend.app.database import make_engine, make_migration_engine, upgrade_database
from backend.app.db_context import Actor, authenticated_subject
from backend.app.seed import seed_data
from backend.app.services import accounts, administration, bookings, exports
from backend.app.services.common import DomainError, now_local
from backend.app.tables import (
    application_accounts,
    audit_events,
    groups,
    metadata,
    recoveries,
    recovery_entitlements,
    session_students,
    sessions,
    students,
)
from scripts import bootstrap_admin
from scripts import restore_business_backup as restore_cli

if TYPE_CHECKING:
    from backend.tests.postgres_support import PostgresHarness


def _seed_accounts(harness: PostgresHarness) -> tuple[str, str, str, str]:
    student_one_auth = "00000000-0000-4000-8000-000000000101"
    student_two_auth = "00000000-0000-4000-8000-000000000102"
    administrator_auth = "00000000-0000-4000-8000-000000000103"
    inactive_student_auth = "00000000-0000-4000-8000-000000000104"
    engine = create_engine(harness.migration_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                insert(students),
                [
                    {
                        "id": 101,
                        "name": "Ana Test",
                        "normalized_name": "ana test",
                        "phone": "+34600000101",
                        "active": True,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                    {
                        "id": 102,
                        "name": "Bea Test",
                        "normalized_name": "bea test",
                        "phone": "+34600000102",
                        "active": True,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                    {
                        "id": 103,
                        "name": "Cris Test",
                        "normalized_name": "cris test",
                        "phone": "+34600000103",
                        "active": True,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                ],
            )
            connection.execute(
                insert(application_accounts),
                [
                    {
                        "id": "00000000-0000-4000-8000-000000000201",
                        "auth_user_id": student_one_auth,
                        "student_id": 101,
                        "email": "ana@example.test",
                        "role": "student",
                        "active": True,
                        "must_change_password": False,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000202",
                        "auth_user_id": student_two_auth,
                        "student_id": 102,
                        "email": "bea@example.test",
                        "role": "student",
                        "active": True,
                        "must_change_password": False,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000203",
                        "auth_user_id": administrator_auth,
                        "student_id": None,
                        "email": "admin@example.test",
                        "role": "administrator",
                        "active": True,
                        "must_change_password": False,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000204",
                        "auth_user_id": inactive_student_auth,
                        "student_id": 103,
                        "email": "cris@example.test",
                        "role": "student",
                        "active": False,
                        "must_change_password": False,
                        "created_at": datetime(2026, 11, 17, tzinfo=UTC),
                    },
                ],
            )
    finally:
        engine.dispose()
    return (
        student_one_auth,
        student_two_auth,
        administrator_auth,
        inactive_student_auth,
    )


def test_postgres_student_account_integrity_errors_are_translated_and_cleaned(
    postgres_migrated: PostgresHarness, monkeypatch
) -> None:
    harness = postgres_migrated
    _student_one_auth, _student_two_auth, administrator_auth, _inactive_auth = (
        _seed_accounts(harness)
    )
    auth_ids = iter(
        (
            "00000000-0000-4000-8000-000000000221",
            "00000000-0000-4000-8000-000000000222",
        )
    )
    deleted_auth_ids = []
    monkeypatch.setattr(
        accounts,
        "create_auth_user",
        lambda email, _password: {"auth_user_id": next(auth_ids), "email": email},
    )
    monkeypatch.setattr(accounts, "delete_auth_user", deleted_auth_ids.append)
    engine = make_engine(harness.app_url)
    try:
        with authenticated_subject(administrator_auth):
            with pytest.raises(DomainError) as duplicate_student:
                accounts.create_student_account(
                    engine, 101, "duplicate@example.test", "synthetic-password"
                )
            with pytest.raises(DomainError) as missing_student:
                accounts.create_student_account(
                    engine, 99999, "missing@example.test", "synthetic-password"
                )

        assert duplicate_student.value.status_code == 409
        assert missing_student.value.status_code == 404
        assert deleted_auth_ids == [
            "00000000-0000-4000-8000-000000000221",
            "00000000-0000-4000-8000-000000000222",
        ]
    finally:
        engine.dispose()


def test_postgres_bootstrap_relinks_a_restored_administrator_without_changing_id(
    postgres_migrated: PostgresHarness,
) -> None:
    engine = create_engine(postgres_migrated.migration_url)
    account_id = "00000000-0000-4000-8000-000000000231"
    auth_user_id = "00000000-0000-4000-8000-000000000232"
    email = "restored-admin@example.test"
    try:
        with engine.begin() as connection:
            connection.execute(
                insert(application_accounts).values(
                    id=account_id,
                    auth_user_id=None,
                    student_id=None,
                    email=email,
                    role="administrator",
                    active=False,
                    must_change_password=True,
                    created_at=datetime(2026, 11, 17, tzinfo=UTC),
                )
            )

        with engine.begin() as connection:
            assert bootstrap_admin._bootstrap(connection, auth_user_id, email) is True

        with engine.connect() as connection:
            restored = (
                connection.execute(
                    select(application_accounts).where(
                        application_accounts.c.id == account_id
                    )
                )
                .mappings()
                .one()
            )
        assert restored["id"] == account_id
        assert restored["auth_user_id"] == auth_user_id
        assert restored["role"] == "administrator"
        assert restored["active"] is True
        assert restored["must_change_password"] is True

        with engine.begin() as connection:
            assert bootstrap_admin._bootstrap(connection, auth_user_id, email) is False
    finally:
        engine.dispose()


def _rows_as_authenticated(connection, auth_user_id: str) -> tuple[int, list[int]]:
    with authenticated_subject(auth_user_id), connection.begin():
        backend_pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
        rows = (
            connection.execute(text("SELECT id FROM public.students ORDER BY id"))
            .scalars()
            .all()
        )
        claims = connection.execute(
            text("SELECT current_setting('request.jwt.claims', true)")
        ).scalar_one()
        marker = connection.execute(
            text("SELECT current_setting('pilates.server_request', true)")
        ).scalar_one()
        role = connection.execute(text("SELECT current_user")).scalar_one()
    assert json.loads(claims) == {"sub": auth_user_id}
    assert marker == "1"
    assert role == "authenticated"
    return backend_pid, rows


def _seed_recovery_race(
    harness: PostgresHarness,
    administrator_auth: str,
    source_student_ids: list[int],
    target_count: int,
    target_occupied: bool,
) -> tuple[list[int], list[int]]:
    now = now_local()
    source_start = now + timedelta(days=2)
    target_start = now + timedelta(days=3)
    migration_engine = create_engine(harness.migration_url)
    try:
        with migration_engine.begin() as connection:
            group_rows = []
            session_rows = []
            assignment_rows = []
            for index, student_id in enumerate(source_student_ids):
                group_id = 301 + index
                session_id = 401 + index
                group_rows.append(
                    {
                        "id": group_id,
                        "name": f"Race origin {index}",
                        "level": "Inicial",
                        "modality": "Mat",
                        "weekday": source_start.weekday(),
                        "start_time": source_start.strftime("%H:%M"),
                        "recurrence": "Puntual",
                        "one_off_date": source_start.date(),
                        "class_type": "group",
                        "capacity": 2,
                        "active": True,
                    }
                )
                session_rows.append(
                    {
                        "id": session_id,
                        "group_id": group_id,
                        "starts_at": source_start,
                        "duration_minutes": 60,
                        "level": "Inicial",
                        "modality": "Mat",
                        "class_type": "group",
                        "capacity": 2,
                        "enabled": True,
                        "manual": True,
                    }
                )
                assignment_rows.append(
                    {"session_id": session_id, "student_id": student_id}
                )
            target_session_ids = []
            for index in range(target_count):
                group_id = 351 + index
                session_id = 451 + index
                target_session_ids.append(session_id)
                group_rows.append(
                    {
                        "id": group_id,
                        "name": f"Race destination {index}",
                        "level": "Avanzado",
                        "modality": "Reformer",
                        "weekday": target_start.weekday(),
                        "start_time": target_start.strftime("%H:%M"),
                        "recurrence": "Puntual",
                        "one_off_date": target_start.date(),
                        "class_type": "group",
                        "capacity": 2,
                        "active": True,
                    }
                )
                session_rows.append(
                    {
                        "id": session_id,
                        "group_id": group_id,
                        "starts_at": target_start + timedelta(minutes=30 * index),
                        "duration_minutes": 60,
                        "level": "Inicial",
                        "modality": "Suelo",
                        "class_type": "group",
                        "capacity": 2,
                        "enabled": True,
                        "manual": True,
                    }
                )
                if target_occupied and index == 0:
                    assignment_rows.append(
                        {"session_id": session_id, "student_id": 103}
                    )
            connection.execute(insert(groups), group_rows)
            connection.execute(insert(sessions), session_rows)
            connection.execute(insert(session_students), assignment_rows)
    finally:
        migration_engine.dispose()

    app_engine = make_engine(harness.app_url)
    absence_ids = []
    try:
        with authenticated_subject(administrator_auth):
            for student_id, index in zip(
                source_student_ids, range(len(source_student_ids)), strict=True
            ):
                absence = bookings.register_absence(
                    app_engine, student_id, 401 + index, registered_at=now
                )
                absence_ids.append(absence["id"])
    finally:
        app_engine.dispose()
    return absence_ids, target_session_ids


def _attempt_recovery(
    harness: PostgresHarness,
    administrator_auth: str,
    absence_id: int,
    target_session_id: int,
    start_barrier: Barrier,
) -> tuple[str, int | None]:
    engine = make_engine(harness.app_url)
    try:
        with authenticated_subject(administrator_auth):
            start_barrier.wait(timeout=15)
            bookings.book_recovery(engine, absence_id, target_session_id)
        return "confirmed", None
    except DomainError as exc:
        return "rejected", exc.status_code
    finally:
        engine.dispose()


def _race_bookings(
    harness: PostgresHarness,
    administrator_auth: str,
    requests: list[tuple[int, int]],
    monkeypatch: pytest.MonkeyPatch,
) -> list[tuple[str, int | None]]:
    # Disable only the in-process guard so these independent connections prove
    # that the PostgreSQL row/advisory locks protect the shared state.
    monkeypatch.setattr(bookings, "MUTATION_LOCK", nullcontext())
    barrier = Barrier(len(requests))
    with ThreadPoolExecutor(max_workers=len(requests)) as executor:
        futures = [
            executor.submit(
                _attempt_recovery,
                harness,
                administrator_auth,
                absence_id,
                target_session_id,
                barrier,
            )
            for absence_id, target_session_id in requests
        ]
        return [future.result(timeout=30) for future in futures]


def test_fresh_migration_sets_role_boundaries_and_rls(
    postgres_migrated: PostgresHarness,
):
    harness = postgres_migrated
    admin_engine = create_engine(harness.admin_url)
    try:
        with admin_engine.connect() as connection:
            role_rows = connection.execute(
                text(
                    """
                    SELECT rolname, rolcanlogin, rolsuper, rolbypassrls, rolinherit,
                           rolcreatedb, rolcreaterole
                    FROM pg_roles
                    WHERE rolname IN (
                        'pilates_app', 'authenticated', 'anon', 'pilates_migrator'
                    )
                    """
                )
            ).all()
            roles = {row.rolname: row for row in role_rows}
            assert roles["pilates_app"][1:] == (True, False, False, False, False, False)
            assert roles["authenticated"][1:] == (
                False,
                False,
                False,
                False,
                False,
                False,
            )
            assert roles["anon"][1:] == (False, False, False, False, False, False)
            assert roles["pilates_migrator"][1:] == (
                True,
                False,
                False,
                False,
                False,
                False,
            )
            assert connection.execute(
                text("SELECT pg_has_role('pilates_app', 'authenticated', 'MEMBER')")
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_table_privilege('pilates_app', 'public.students', 'SELECT')"
                )
            ).scalar_one()
            assert not connection.execute(
                text("SELECT has_schema_privilege('pilates_app', 'public', 'USAGE')")
            ).scalar_one()
            assert not connection.execute(
                text("SELECT has_schema_privilege('pilates_app', 'public', 'CREATE')")
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_database_privilege('pilates_app', current_database(), 'CREATE')"
                )
            ).scalar_one()
            assert not connection.execute(
                text("SELECT has_schema_privilege('pilates_migrator', 'auth', 'USAGE')")
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_schema_privilege('pilates_migrator', 'auth', 'CREATE')"
                )
            ).scalar_one()
            assert not connection.execute(
                text("SELECT has_schema_privilege('pilates_app', 'auth', 'USAGE')")
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_function_privilege('authenticated', "
                    "'public.app_verified_auth_user_id()', 'EXECUTE')"
                )
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_function_privilege('pilates_app', "
                    "'public.app_verified_auth_user_id()', 'EXECUTE')"
                )
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_function_privilege('pilates_app', 'auth.uid()', 'EXECUTE')"
                )
            ).scalar_one()
            assert (
                connection.execute(
                    text(
                        """
                    SELECT pg_get_userbyid(relowner)
                    FROM pg_class
                    WHERE oid = 'public.students'::regclass
                    """
                    )
                ).scalar_one()
                == "pilates_migrator"
            )
            assert (
                connection.execute(
                    text(
                        "SELECT pg_get_userbyid(proowner) FROM pg_proc "
                        "WHERE oid = 'public.app_is_admin()'::regprocedure"
                    )
                ).scalar_one()
                == "pilates_migrator"
            )
            assert (
                connection.execute(
                    text(
                        "SELECT pg_get_userbyid(proowner) FROM pg_proc "
                        "WHERE oid = 'public.app_verified_auth_user_id()'::regprocedure"
                    )
                ).scalar_one()
                == "pilates_migrator"
            )
            assert not connection.execute(
                text(
                    "SELECT prosecdef FROM pg_proc "
                    "WHERE oid = 'public.app_verified_auth_user_id()'::regprocedure"
                )
            ).scalar_one()
            assert connection.execute(
                text(
                    "SELECT proconfig FROM pg_proc "
                    "WHERE oid = 'public.app_verified_auth_user_id()'::regprocedure"
                )
            ).scalar_one() == ["search_path=pg_catalog"]
            for signature in (
                "public.app_lookup_account(text)",
                "public.app_is_admin()",
                "public.app_student_id()",
                "public.app_complete_initial_password_change(text)",
            ):
                definition = connection.execute(
                    text("SELECT pg_get_functiondef(CAST(:signature AS regprocedure))"),
                    {"signature": signature},
                ).scalar_one()
                assert "auth.uid()" not in definition
                assert "public.app_verified_auth_user_id()" in definition
            assert connection.execute(
                text(
                    """
                    SELECT relrowsecurity
                    FROM pg_class
                    WHERE oid = 'public.students'::regclass
                    """
                )
            ).scalar_one()
            assert connection.execute(
                text("SELECT has_schema_privilege('authenticated', 'public', 'USAGE')")
            ).scalar_one()
            assert connection.execute(
                text(
                    "SELECT has_table_privilege('authenticated', 'public.students', 'SELECT')"
                )
            ).scalar_one()
            assert not connection.execute(
                text("SELECT has_table_privilege('anon', 'public.students', 'SELECT')")
            ).scalar_one()
            assert not connection.execute(
                text(
                    "SELECT has_table_privilege('authenticated', 'public.application_accounts', 'SELECT')"
                )
            ).scalar_one()
            business_tables = set(metadata.tables) - {application_accounts.name}
            table_security = dict(
                connection.execute(
                    text(
                        "SELECT tablename, rowsecurity FROM pg_tables "
                        "WHERE schemaname = 'public'"
                    )
                ).all()
            )
            assert business_tables <= table_security.keys()
            assert all(table_security[name] for name in business_tables)
            assert table_security[application_accounts.name]
    finally:
        admin_engine.dispose()


def test_application_login_has_no_business_access_before_set_role(
    postgres_migrated: PostgresHarness,
) -> None:
    harness = postgres_migrated
    _seed_accounts(harness)
    direct_engine = create_engine(harness.app_url)
    try:
        with direct_engine.connect() as connection, pytest.raises(DBAPIError) as error:
            connection.execute(text("SELECT count(*) FROM public.students"))
        assert getattr(error.value.orig, "sqlstate", None) == "42501"

        claims_to_try = (
            None,
            {"sub": "00000000-0000-4000-8000-000000000101"},
            {
                "sub": "00000000-0000-4000-8000-000000000101",
                "pilates.server_request": "1",
            },
        )
        for claims in claims_to_try:
            with direct_engine.connect() as connection, connection.begin():
                connection.exec_driver_sql("SET LOCAL ROLE authenticated")
                if claims is not None:
                    connection.execute(
                        text("SELECT set_config('request.jwt.claims', :claims, true)"),
                        {"claims": json.dumps(claims)},
                    )
                assert (
                    connection.execute(
                        text("SELECT count(*) FROM public.students")
                    ).scalar_one()
                    == 0
                )
                assert (
                    connection.execute(
                        text(
                            "SELECT count(*) FROM public.app_lookup_account(:subject)"
                        ),
                        {"subject": "00000000-0000-4000-8000-000000000101"},
                    ).scalar_one()
                    == 0
                )
                assert not connection.execute(
                    text("SELECT public.app_is_admin()")
                ).scalar_one()
                assert (
                    connection.execute(
                        text("SELECT public.app_student_id()")
                    ).scalar_one()
                    is None
                )

        with direct_engine.connect() as connection:
            with pytest.raises(DBAPIError) as helper_error, connection.begin():
                connection.exec_driver_sql("SET LOCAL ROLE authenticated")
                connection.execute(text("SELECT public.app_verified_auth_user_id()"))
            assert getattr(helper_error.value.orig, "sqlstate", None) == "42501"

        with direct_engine.connect() as connection:
            with pytest.raises(DBAPIError) as rpc_error, connection.begin():
                connection.exec_driver_sql("SET LOCAL ROLE authenticated")
                connection.execute(
                    text("SELECT set_config('request.jwt.claims', :claims, true)"),
                    {
                        "claims": json.dumps(
                            {
                                "sub": "00000000-0000-4000-8000-000000000103",
                                "pilates.server_request": "1",
                            }
                        )
                    },
                )
                connection.execute(
                    text("SELECT public.app_deactivate_student_account(101)")
                )
            assert getattr(rpc_error.value.orig, "sqlstate", None) == "42501"

        migration_engine = create_engine(harness.migration_url)
        try:
            with migration_engine.connect() as connection:
                assert connection.execute(
                    text(
                        "SELECT active FROM public.application_accounts "
                        "WHERE student_id = 101"
                    )
                ).scalar_one()
        finally:
            migration_engine.dispose()
    finally:
        direct_engine.dispose()


def test_verified_request_identity_fails_closed_for_invalid_context(
    postgres_migrated: PostgresHarness,
) -> None:
    engine = create_engine(postgres_migrated.migration_url)
    cases = (
        (None, None, None),
        ("1", None, None),
        ("1", "{}", None),
        ("1", "{", None),
        ("1", '{"sub":"not-a-uuid"}', None),
        (None, '{"sub":"00000000-0000-4000-8000-000000000101"}', None),
        (
            "1",
            '{"sub":"00000000-0000-4000-8000-000000000101"}',
            "00000000-0000-4000-8000-000000000101",
        ),
    )
    try:
        with engine.connect() as connection:
            for marker, claims, expected in cases:
                with connection.begin():
                    connection.execute(
                        text(
                            "SELECT set_config('pilates.server_request', :marker, true)"
                        ),
                        {"marker": marker or ""},
                    )
                    connection.execute(
                        text("SELECT set_config('request.jwt.claims', :claims, true)"),
                        {"claims": claims or ""},
                    )
                    actual = connection.execute(
                        text("SELECT public.app_verified_auth_user_id()::text")
                    ).scalar_one()
                    assert actual == expected
    finally:
        engine.dispose()


def test_application_transactions_scope_student_rows_and_reset_pooled_identity(
    postgres_migrated: PostgresHarness,
) -> None:
    harness = postgres_migrated
    (
        student_one_auth,
        student_two_auth,
        administrator_auth,
        inactive_student_auth,
    ) = _seed_accounts(harness)
    engine = make_engine(harness.app_url)
    try:
        with engine.connect() as connection:
            first_pid, first_rows = _rows_as_authenticated(connection, student_one_auth)
            second_pid, second_rows = _rows_as_authenticated(
                connection, student_two_auth
            )
            admin_pid, admin_rows = _rows_as_authenticated(
                connection, administrator_auth
            )
            inactive_pid, inactive_rows = _rows_as_authenticated(
                connection, inactive_student_auth
            )
        assert first_pid == second_pid == admin_pid == inactive_pid
        assert first_rows == [101]
        assert second_rows == [102]
        assert admin_rows == [101, 102, 103]
        assert inactive_rows == []
    finally:
        engine.dispose()


def test_postgres_export_keeps_a_repeatable_read_snapshot_during_writes(
    postgres_migrated: PostgresHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = postgres_migrated
    _student_one_auth, _student_two_auth, administrator_auth, _inactive_auth = (
        _seed_accounts(harness)
    )
    application_engine = make_engine(harness.app_url)
    writer_engine = create_engine(harness.migration_url)
    original_serialize = exports._serialize
    writer_has_updated = False

    def update_student_after_snapshot_starts(value):
        nonlocal writer_has_updated
        if not writer_has_updated:
            writer_has_updated = True
            with writer_engine.begin() as writer:
                writer.execute(
                    update(students)
                    .where(students.c.id == 101)
                    .values(name="Ana Updated", normalized_name="ana updated")
                )
        return original_serialize(value)

    monkeypatch.setattr(exports, "_serialize", update_student_after_snapshot_starts)
    try:
        with authenticated_subject(administrator_auth):
            content, _filename = exports.export_json(application_engine)
        exported = json.loads(content)
        assert writer_has_updated
        assert exported["applicationAccounts"]
        assert all(
            "auth_user_id" not in account for account in exported["applicationAccounts"]
        )
        assert next(row for row in exported["students"] if row["id"] == 101)[
            "name"
        ] == ("Ana Test")
        with writer_engine.connect() as writer:
            assert (
                writer.execute(
                    select(students.c.name).where(students.c.id == 101)
                ).scalar_one()
                == "Ana Updated"
            )
    finally:
        application_engine.dispose()
        writer_engine.dispose()


def test_postgres_admin_profile_correction_preserves_private_account_link(
    postgres_migrated: PostgresHarness,
) -> None:
    harness = postgres_migrated
    _student_one_auth, _student_two_auth, administrator_auth, _inactive_auth = (
        _seed_accounts(harness)
    )
    engine = make_engine(harness.app_url)
    migration_engine = create_engine(harness.migration_url)
    actor = Actor(
        account_id="00000000-0000-4000-8000-000000000203",
        auth_user_id=administrator_auth,
        role="administrator",
        student_id=None,
        email="admin@example.test",
        active=True,
        must_change_password=False,
    )
    try:
        with authenticated_subject(administrator_auth):
            result = administration.correct_student_profile(
                engine,
                101,
                "Ana Corregida",
                "+34600000111",
                actor,
                "Corrección sintética",
            )
        assert result == {
            "id": 101,
            "name": "Ana Corregida",
            "phone": "+34600000111",
        }
        with migration_engine.connect() as connection:
            account_link = connection.execute(
                select(application_accounts.c.student_id).where(
                    application_accounts.c.id == "00000000-0000-4000-8000-000000000201"
                )
            ).scalar_one()
            audit_payload = connection.execute(
                select(audit_events.c.before_json, audit_events.c.after_json).where(
                    audit_events.c.action == "student_profile_corrected"
                )
            ).one()
        assert account_link == 101
        assert "accountId" not in json.loads(audit_payload.before_json)
        assert "accountId" not in json.loads(audit_payload.after_json)
    finally:
        engine.dispose()
        migration_engine.dispose()


def test_postgres_restore_preserves_business_ids_relations_and_audit(
    postgres_migrated: PostgresHarness, tmp_path, fixed_clock, monkeypatch
) -> None:
    harness = postgres_migrated
    source_url = f"sqlite:///{(tmp_path / 'business-source.sqlite').as_posix()}"
    upgrade_database(source_url)
    source_engine = make_engine(source_url)
    admin_account_id = "00000000-0000-4000-8000-000000000301"
    try:
        seed_data(source_engine, fixed_clock)
        with source_engine.begin() as connection:
            connection.execute(
                insert(application_accounts).values(
                    id=admin_account_id,
                    auth_user_id="00000000-0000-4000-8000-000000000302",
                    student_id=None,
                    email="restore-admin@example.test",
                    role="administrator",
                    active=True,
                    must_change_password=False,
                    created_at=fixed_clock,
                )
            )
            connection.execute(
                insert(audit_events).values(
                    actor_account_id=admin_account_id,
                    action="corrected",
                    entity_type="student",
                    entity_id="1",
                    reason="synthetic restore test",
                    before_json='{"name":"Antes"}',
                    after_json='{"name":"Después"}',
                    created_at=fixed_clock,
                )
            )
        content, _filename = exports.export_json(source_engine)
    finally:
        source_engine.dispose()

    payload = json.loads(content)
    backup_path = tmp_path / "business-backup.json"
    backup_path.write_bytes(content)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", harness.migration_url)
    monkeypatch.setattr(sys, "argv", ["restore_business_backup.py", str(backup_path)])
    assert restore_cli.main() == 0

    destination_engine = make_migration_engine()
    try:
        with destination_engine.connect() as connection:
            restored_student_ids = (
                connection.execute(select(students.c.id).order_by(students.c.id))
                .scalars()
                .all()
            )
            restored_group_student_ids = connection.execute(
                select(
                    session_students.c.session_id, session_students.c.student_id
                ).order_by(session_students.c.session_id, session_students.c.student_id)
            ).all()
            restored_account = (
                connection.execute(
                    select(application_accounts).where(
                        application_accounts.c.id == admin_account_id
                    )
                )
                .mappings()
                .one()
            )
            restored_audit = (
                connection.execute(
                    select(audit_events).where(
                        audit_events.c.actor_account_id == admin_account_id
                    )
                )
                .mappings()
                .one()
            )
            restored_recovery_count = connection.execute(
                select(func.count()).select_from(recoveries)
            ).scalar_one()
        assert restored_student_ids == [row["id"] for row in payload["students"]]
        assert restored_group_student_ids == [
            (row["session_id"], row["student_id"])
            for row in sorted(
                payload["sessionStudents"],
                key=lambda row: (row["session_id"], row["student_id"]),
            )
        ]
        assert restored_account["id"] == admin_account_id
        assert restored_account["auth_user_id"] is None
        assert restored_account["active"] is False
        assert restored_account["must_change_password"] is True
        assert restored_audit["reason"] == "synthetic restore test"
        assert restored_audit["actor_account_id"] == admin_account_id
        assert restored_recovery_count == len(payload["recoveries"])
        with destination_engine.begin() as connection:
            new_audit = connection.execute(
                insert(audit_events)
                .values(
                    actor_account_id=admin_account_id,
                    action="sequence-check",
                    entity_type="test",
                    entity_id="sequence",
                    reason="verify restored sequence",
                    created_at=fixed_clock,
                )
                .returning(audit_events.c.id)
            ).scalar_one()
        assert new_audit > restored_audit["id"]
    finally:
        destination_engine.dispose()


def test_postgres_concurrent_recoveries_compete_for_the_last_target_place(
    postgres_migrated: PostgresHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = postgres_migrated
    _student_one_auth, _student_two_auth, administrator_auth, _inactive_auth = (
        _seed_accounts(harness)
    )
    absence_ids, target_ids = _seed_recovery_race(
        harness,
        administrator_auth,
        [101, 102],
        target_count=1,
        target_occupied=True,
    )
    outcomes = _race_bookings(
        harness,
        administrator_auth,
        [(absence_ids[0], target_ids[0]), (absence_ids[1], target_ids[0])],
        monkeypatch,
    )
    assert sorted(result[0] for result in outcomes) == ["confirmed", "rejected"]
    assert [result[1] for result in outcomes if result[0] == "rejected"] == [409]

    engine = create_engine(harness.migration_url)
    try:
        with engine.connect() as connection:
            assert (
                connection.execute(
                    select(func.count())
                    .select_from(recoveries)
                    .where(
                        recoveries.c.session_id == target_ids[0],
                        recoveries.c.status == "confirmed",
                    )
                ).scalar_one()
                == 1
            )
            statuses = (
                connection.execute(
                    select(recovery_entitlements.c.status)
                    .where(recovery_entitlements.c.absence_id.in_(absence_ids))
                    .order_by(recovery_entitlements.c.absence_id)
                )
                .scalars()
                .all()
            )
            assert statuses.count("consumed") == 1
            assert statuses.count("available") == 1
    finally:
        engine.dispose()


def test_postgres_concurrent_bookings_compete_for_the_same_entitlement(
    postgres_migrated: PostgresHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = postgres_migrated
    _student_one_auth, _student_two_auth, administrator_auth, _inactive_auth = (
        _seed_accounts(harness)
    )
    absence_ids, target_ids = _seed_recovery_race(
        harness,
        administrator_auth,
        [101],
        target_count=2,
        target_occupied=False,
    )
    outcomes = _race_bookings(
        harness,
        administrator_auth,
        [(absence_ids[0], target_ids[0]), (absence_ids[0], target_ids[1])],
        monkeypatch,
    )
    assert sorted(result[0] for result in outcomes) == ["confirmed", "rejected"]
    assert [result[1] for result in outcomes if result[0] == "rejected"] == [409]

    engine = create_engine(harness.migration_url)
    try:
        with engine.connect() as connection:
            assert (
                connection.execute(
                    select(func.count())
                    .select_from(recoveries)
                    .where(
                        recoveries.c.absence_id == absence_ids[0],
                        recoveries.c.status == "confirmed",
                    )
                ).scalar_one()
                == 1
            )
            assert (
                connection.execute(
                    select(recovery_entitlements.c.status).where(
                        recovery_entitlements.c.absence_id == absence_ids[0]
                    )
                ).scalar_one()
                == "consumed"
            )
    finally:
        engine.dispose()
