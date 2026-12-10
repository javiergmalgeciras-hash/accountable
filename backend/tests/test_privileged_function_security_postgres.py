from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import pytest
from sqlalchemy import create_engine, insert, text
from sqlalchemy.exc import DBAPIError

from backend.app.tables import (
    application_accounts,
    groups,
    session_students,
    sessions,
    students,
)

if TYPE_CHECKING:
    from backend.tests.postgres_support import PostgresHarness

ADMIN_AUTH = "00000000-0000-4000-8000-000000000501"
ACTIVE_STUDENT_AUTH = "00000000-0000-4000-8000-000000000502"
INACTIVE_STUDENT_AUTH = "00000000-0000-4000-8000-000000000503"
PENDING_STUDENT_AUTH = "00000000-0000-4000-8000-000000000504"
RESTORED_STUDENT_AUTH = "00000000-0000-4000-8000-000000000505"
INACTIVE_ADMIN_AUTH = "00000000-0000-4000-8000-000000000506"
PRIVILEGED_FUNCTIONS = (
    "public.app_lookup_account(text)",
    "public.app_is_admin()",
    "public.app_student_id()",
    "public.app_complete_initial_password_change(text)",
    "public.app_session_occupancy(integer)",
    "public.app_lock_session(integer)",
    "public.app_create_student_account(text, text, integer, text)",
    "public.app_link_restored_student_account(text, integer, text)",
    "public.app_deactivate_student_account(integer)",
    "public.app_student_account_status()",
    "public.app_export_accounts()",
)


def _seed_accounts(harness: PostgresHarness) -> None:
    created_at = datetime(2026, 11, 17, tzinfo=UTC)
    migration_engine = create_engine(harness.migration_url)
    try:
        with migration_engine.begin() as connection:
            connection.execute(
                insert(students),
                [
                    {
                        "id": student_id,
                        "name": name,
                        "normalized_name": name.casefold(),
                        "phone": f"+34600000{student_id:03d}",
                        "active": True,
                        "created_at": created_at,
                    }
                    for student_id, name in (
                        (501, "Alba Security"),
                        (502, "Berta Security"),
                        (503, "Celia Security"),
                        (504, "Diana Security"),
                        (505, "Elena Security"),
                    )
                ],
            )
            connection.execute(
                insert(groups).values(
                    id=901,
                    name="Security regression group",
                    level="open",
                    modality="mat",
                    weekday=2,
                    start_time="17:00",
                    recurrence="Semanal",
                    class_type="group",
                    capacity=8,
                    active=True,
                )
            )
            connection.execute(
                insert(sessions).values(
                    id=901,
                    group_id=901,
                    starts_at=created_at,
                    duration_minutes=50,
                    level="open",
                    modality="mat",
                    class_type="group",
                    capacity=8,
                    enabled=True,
                    manual=False,
                )
            )
            connection.execute(
                insert(session_students).values(session_id=901, student_id=501)
            )
            connection.execute(
                insert(application_accounts),
                [
                    {
                        "id": "00000000-0000-4000-8000-000000000601",
                        "auth_user_id": ADMIN_AUTH,
                        "student_id": None,
                        "email": "admin-security@example.test",
                        "role": "administrator",
                        "active": True,
                        "must_change_password": False,
                        "created_at": created_at,
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000602",
                        "auth_user_id": ACTIVE_STUDENT_AUTH,
                        "student_id": 501,
                        "email": "active-security@example.test",
                        "role": "student",
                        "active": True,
                        "must_change_password": False,
                        "created_at": created_at,
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000603",
                        "auth_user_id": INACTIVE_STUDENT_AUTH,
                        "student_id": 502,
                        "email": "inactive-security@example.test",
                        "role": "student",
                        "active": False,
                        "must_change_password": True,
                        "created_at": created_at,
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000604",
                        "auth_user_id": PENDING_STUDENT_AUTH,
                        "student_id": 503,
                        "email": "pending-security@example.test",
                        "role": "student",
                        "active": True,
                        "must_change_password": True,
                        "created_at": created_at,
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000605",
                        "auth_user_id": None,
                        "student_id": 504,
                        "email": "restored-security@example.test",
                        "role": "student",
                        "active": False,
                        "must_change_password": True,
                        "created_at": created_at,
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000606",
                        "auth_user_id": INACTIVE_ADMIN_AUTH,
                        "student_id": None,
                        "email": "inactive-admin-security@example.test",
                        "role": "administrator",
                        "active": False,
                        "must_change_password": False,
                        "created_at": created_at,
                    },
                ],
            )
    finally:
        migration_engine.dispose()


def _invoke_as_role(
    connection_url: str,
    *,
    role: str,
    auth_subject: str,
    statement: str,
    params: Mapping[str, object] | None = None,
    server_marker: str | None = None,
    marker_claim: bool = False,
) -> list[tuple[Any, ...]]:
    if role not in {"anon", "authenticated"}:
        raise ValueError("Unsupported test role")

    engine = create_engine(connection_url)
    claims: dict[str, str] = {"sub": auth_subject}
    if marker_claim:
        claims["pilates.server_request"] = "1"
    try:
        with engine.connect() as connection, connection.begin():
            connection.exec_driver_sql(f"SET LOCAL ROLE {role}")
            connection.execute(
                text("SELECT set_config('request.jwt.claims', :claims, true)"),
                {"claims": json.dumps(claims)},
            )
            if server_marker is not None:
                connection.execute(
                    text("SELECT set_config('pilates.server_request', :marker, true)"),
                    {"marker": server_marker},
                )
            rows = connection.execute(text(statement), params or {}).all()
            return [tuple(row) for row in rows]
    finally:
        engine.dispose()


def _assert_forbidden(error: DBAPIError) -> None:
    assert getattr(error.orig, "sqlstate", None) == "42501"


def _read_account(harness: PostgresHarness, student_id: int) -> tuple:
    engine = create_engine(harness.migration_url)
    try:
        with engine.connect() as connection:
            return connection.execute(
                text(
                    "SELECT auth_user_id, active, must_change_password "
                    "FROM public.application_accounts WHERE student_id = :student_id"
                ),
                {"student_id": student_id},
            ).one()
    finally:
        engine.dispose()


def test_privileged_rpc_execution_is_limited_to_authenticated(
    postgres_migrated: PostgresHarness,
) -> None:
    engine = create_engine(postgres_migrated.admin_url)
    try:
        with engine.connect() as connection:
            for signature in PRIVILEGED_FUNCTIONS:
                privileges = connection.execute(
                    text(
                        "SELECT has_function_privilege('authenticated', "
                        "CAST(:signature AS regprocedure), 'EXECUTE'), "
                        "has_function_privilege('anon', "
                        "CAST(:signature AS regprocedure), 'EXECUTE')"
                    ),
                    {"signature": signature},
                ).one()
                assert privileges == (True, False), signature
    finally:
        engine.dispose()


def test_privileged_rpc_functions_fail_closed_without_server_marker(
    postgres_migrated: PostgresHarness,
) -> None:
    harness = postgres_migrated
    _seed_accounts(harness)

    safe_calls = (
        (
            "SELECT * FROM public.app_lookup_account(:auth_user_id)",
            {"auth_user_id": ADMIN_AUTH},
            [],
        ),
        ("SELECT public.app_is_admin()", {}, [(False,)]),
        ("SELECT public.app_student_id()", {}, [(None,)]),
        (
            "SELECT * FROM public.app_session_occupancy(:session_id)",
            {"session_id": 901},
            [],
        ),
    )
    for statement, params, expected in safe_calls:
        assert (
            _invoke_as_role(
                harness.app_url,
                role="authenticated",
                auth_subject=ADMIN_AUTH,
                statement=statement,
                params=params,
                marker_claim=True,
            )
            == expected
        )

    blocked_calls = (
        (
            "SELECT public.app_complete_initial_password_change(:auth_user_id)",
            {"auth_user_id": ADMIN_AUTH},
        ),
        (
            "SELECT public.app_create_student_account(:id, :auth_user_id, :student_id, :email)",
            {
                "id": "00000000-0000-4000-8000-000000000701",
                "auth_user_id": "00000000-0000-4000-8000-000000000702",
                "student_id": 501,
                "email": "no-marker@example.test",
            },
        ),
        (
            "SELECT public.app_deactivate_student_account(:student_id)",
            {"student_id": 501},
        ),
        ("SELECT * FROM public.app_export_accounts()", {}),
        (
            "SELECT public.app_link_restored_student_account(:auth_user_id, :student_id, :email)",
            {
                "auth_user_id": "00000000-0000-4000-8000-000000000703",
                "student_id": 504,
                "email": "restored-security@example.test",
            },
        ),
        (
            "SELECT public.app_lock_session(:session_id)",
            {"session_id": 9999},
        ),
        ("SELECT public.app_student_account_status()", {}),
    )
    for statement, params in blocked_calls:
        with pytest.raises(DBAPIError) as error:
            _invoke_as_role(
                harness.app_url,
                role="authenticated",
                auth_subject=ADMIN_AUTH,
                statement=statement,
                params=params,
                marker_claim=True,
            )
        _assert_forbidden(error.value)

    assert _read_account(harness, 501) == (ACTIVE_STUDENT_AUTH, True, False)
    assert _read_account(harness, 503) == (PENDING_STUDENT_AUTH, True, True)
    assert _read_account(harness, 504) == (None, False, True)

    with pytest.raises(DBAPIError) as anon_error:
        _invoke_as_role(
            harness.admin_url,
            role="anon",
            auth_subject=ADMIN_AUTH,
            statement="SELECT * FROM public.app_export_accounts()",
            server_marker="1",
        )
    _assert_forbidden(anon_error.value)


def test_privileged_account_functions_bind_verified_identity_and_role(
    postgres_migrated: PostgresHarness,
) -> None:
    harness = postgres_migrated
    _seed_accounts(harness)

    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ADMIN_AUTH,
        statement="SELECT public.app_is_admin()",
        server_marker="1",
    ) == [(True,)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ACTIVE_STUDENT_AUTH,
        statement="SELECT public.app_student_id()",
        server_marker="1",
    ) == [(501,)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=PENDING_STUDENT_AUTH,
        statement="SELECT public.app_student_id()",
        server_marker="1",
    ) == [(None,)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ACTIVE_STUDENT_AUTH,
        statement="SELECT occupied, capacity FROM public.app_session_occupancy(:session_id)",
        params={"session_id": 901},
        server_marker="1",
    ) == [(1, 8)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ACTIVE_STUDENT_AUTH,
        statement="SELECT public.app_lock_session(:session_id)",
        params={"session_id": 901},
        server_marker="1",
    ) == [(True,)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=INACTIVE_ADMIN_AUTH,
        statement="SELECT public.app_is_admin()",
        server_marker="1",
    ) == [(False,)]

    assert (
        _invoke_as_role(
            harness.app_url,
            role="authenticated",
            auth_subject=ACTIVE_STUDENT_AUTH,
            statement="SELECT auth_user_id FROM public.app_lookup_account(:auth_user_id)",
            params={"auth_user_id": ADMIN_AUTH},
            server_marker="1",
        )
        == []
    )
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ACTIVE_STUDENT_AUTH,
        statement="SELECT student_id FROM public.app_lookup_account(:auth_user_id)",
        params={"auth_user_id": ACTIVE_STUDENT_AUTH},
        server_marker="1",
    ) == [(501,)]

    with pytest.raises(DBAPIError) as mismatched_change:
        _invoke_as_role(
            harness.app_url,
            role="authenticated",
            auth_subject=ACTIVE_STUDENT_AUTH,
            statement="SELECT public.app_complete_initial_password_change(:auth_user_id)",
            params={"auth_user_id": PENDING_STUDENT_AUTH},
            server_marker="1",
        )
    _assert_forbidden(mismatched_change.value)
    assert _read_account(harness, 503) == (PENDING_STUDENT_AUTH, True, True)

    admin_only_calls = (
        (
            "SELECT public.app_create_student_account(:id, :auth_user_id, :student_id, :email)",
            {
                "id": "00000000-0000-4000-8000-000000000711",
                "auth_user_id": "00000000-0000-4000-8000-000000000712",
                "student_id": 501,
                "email": "unauthorized-create@example.test",
            },
        ),
        (
            "SELECT public.app_deactivate_student_account(:student_id)",
            {"student_id": 501},
        ),
        ("SELECT * FROM public.app_export_accounts()", {}),
        (
            "SELECT public.app_link_restored_student_account(:auth_user_id, :student_id, :email)",
            {
                "auth_user_id": "00000000-0000-4000-8000-000000000713",
                "student_id": 504,
                "email": "restored-security@example.test",
            },
        ),
        ("SELECT * FROM public.app_student_account_status()", {}),
    )
    for auth_subject in (ACTIVE_STUDENT_AUTH, INACTIVE_ADMIN_AUTH):
        for statement, params in admin_only_calls:
            with pytest.raises(DBAPIError) as error:
                _invoke_as_role(
                    harness.app_url,
                    role="authenticated",
                    auth_subject=auth_subject,
                    statement=statement,
                    params=params,
                    server_marker="1",
                )
            _assert_forbidden(error.value)
    assert _read_account(harness, 501) == (ACTIVE_STUDENT_AUTH, True, False)
    assert _read_account(harness, 504) == (None, False, True)

    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=INACTIVE_STUDENT_AUTH,
        statement="SELECT public.app_is_admin()",
        server_marker="1",
    ) == [(False,)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=INACTIVE_STUDENT_AUTH,
        statement="SELECT public.app_student_id()",
        server_marker="1",
    ) == [(None,)]
    assert (
        _invoke_as_role(
            harness.app_url,
            role="authenticated",
            auth_subject=INACTIVE_STUDENT_AUTH,
            statement="SELECT * FROM public.app_session_occupancy(:session_id)",
            params={"session_id": 901},
            server_marker="1",
        )
        == []
    )
    with pytest.raises(DBAPIError) as inactive_lock:
        _invoke_as_role(
            harness.app_url,
            role="authenticated",
            auth_subject=INACTIVE_STUDENT_AUTH,
            statement="SELECT public.app_lock_session(:session_id)",
            params={"session_id": 901},
            server_marker="1",
        )
    _assert_forbidden(inactive_lock.value)
    with pytest.raises(DBAPIError) as inactive_password_change:
        _invoke_as_role(
            harness.app_url,
            role="authenticated",
            auth_subject=INACTIVE_STUDENT_AUTH,
            statement="SELECT public.app_complete_initial_password_change(:auth_user_id)",
            params={"auth_user_id": INACTIVE_STUDENT_AUTH},
            server_marker="1",
        )
    _assert_forbidden(inactive_password_change.value)
    assert _read_account(harness, 502) == (INACTIVE_STUDENT_AUTH, False, True)

    with pytest.raises(DBAPIError) as admin_error:
        _invoke_as_role(
            harness.app_url,
            role="authenticated",
            auth_subject=ADMIN_AUTH,
            statement="SELECT public.app_complete_initial_password_change(:auth_user_id)",
            params={"auth_user_id": ADMIN_AUTH},
            server_marker="1",
        )
    _assert_forbidden(admin_error.value)

    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ADMIN_AUTH,
        statement="SELECT public.app_create_student_account(:id, :auth_user_id, :student_id, :email)",
        params={
            "id": "00000000-0000-4000-8000-000000000721",
            "auth_user_id": "00000000-0000-4000-8000-000000000722",
            "student_id": 505,
            "email": "created-security@example.test",
        },
        server_marker="1",
    ) == [("00000000-0000-4000-8000-000000000721",)]
    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ADMIN_AUTH,
        statement="SELECT public.app_link_restored_student_account(:auth_user_id, :student_id, :email)",
        params={
            "auth_user_id": RESTORED_STUDENT_AUTH,
            "student_id": 504,
            "email": "restored-security@example.test",
        },
        server_marker="1",
    ) == [("00000000-0000-4000-8000-000000000605",)]
    _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=PENDING_STUDENT_AUTH,
        statement="SELECT public.app_complete_initial_password_change(:auth_user_id)",
        params={"auth_user_id": PENDING_STUDENT_AUTH},
        server_marker="1",
    )
    assert _read_account(harness, 503) == (PENDING_STUDENT_AUTH, True, False)

    exported = _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ADMIN_AUTH,
        statement="SELECT id, student_id, email FROM public.app_export_accounts()",
        server_marker="1",
    )
    assert any(row[1] == 501 for row in exported)
    assert all(len(row) == 3 for row in exported)
    statuses = _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ADMIN_AUTH,
        statement="SELECT student_id, has_account FROM public.app_student_account_status()",
        server_marker="1",
    )
    assert {row[0] for row in statuses} == {501, 502, 503, 504, 505}

    assert _invoke_as_role(
        harness.app_url,
        role="authenticated",
        auth_subject=ADMIN_AUTH,
        statement="SELECT public.app_deactivate_student_account(:student_id)",
        params={"student_id": 505},
        server_marker="1",
    ) == [("00000000-0000-4000-8000-000000000722",)]
    assert _read_account(harness, 505) == (
        "00000000-0000-4000-8000-000000000722",
        False,
        True,
    )
