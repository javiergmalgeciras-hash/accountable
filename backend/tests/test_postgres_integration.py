from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import create_engine, insert, text
from sqlalchemy.exc import DBAPIError

from backend.app.database import make_engine
from backend.app.db_context import authenticated_subject
from backend.app.tables import application_accounts, metadata, students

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
            assert connection.execute(
                text("SELECT has_schema_privilege('pilates_migrator', 'auth', 'USAGE')")
            ).scalar_one()
            assert connection.execute(
                text(
                    "SELECT has_function_privilege('pilates_migrator', 'auth.uid()', 'EXECUTE')"
                )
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
    finally:
        direct_engine.dispose()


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
