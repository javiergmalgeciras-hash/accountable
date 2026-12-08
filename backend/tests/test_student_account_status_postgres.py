from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, insert, text
from sqlalchemy.exc import DBAPIError

from backend.app.database import make_engine
from backend.app.db_context import authenticated_subject
from backend.app.services.students import list_students
from backend.app.tables import application_accounts, students


def test_postgres_student_status_uses_admin_only_function(postgres_migrated):
    harness = postgres_migrated
    administrator_auth = "00000000-0000-4000-8000-000000000403"
    linked_auth = "00000000-0000-4000-8000-000000000404"
    now = datetime(2026, 11, 17, tzinfo=UTC)
    migration_engine = create_engine(harness.migration_url)
    try:
        with migration_engine.begin() as connection:
            connection.execute(
                insert(students),
                [
                    {
                        "id": 401,
                        "name": "Sin acceso",
                        "normalized_name": "sin acceso",
                        "phone": "+34600000401",
                        "active": True,
                        "created_at": now,
                    },
                    {
                        "id": 402,
                        "name": "Con acceso",
                        "normalized_name": "con acceso",
                        "phone": "+34600000402",
                        "active": True,
                        "created_at": now,
                    },
                ],
            )
            connection.execute(
                insert(application_accounts),
                [
                    {
                        "id": "00000000-0000-4000-8000-000000000405",
                        "auth_user_id": administrator_auth,
                        "student_id": None,
                        "email": "admin-status@example.test",
                        "role": "administrator",
                        "active": True,
                        "must_change_password": False,
                        "created_at": now,
                    },
                    {
                        "id": "00000000-0000-4000-8000-000000000406",
                        "auth_user_id": linked_auth,
                        "student_id": 402,
                        "email": "student-status@example.test",
                        "role": "student",
                        "active": True,
                        "must_change_password": True,
                        "created_at": now,
                    },
                ],
            )
    finally:
        migration_engine.dispose()

    app_engine = make_engine(harness.app_url)
    try:
        with authenticated_subject(administrator_auth):
            records = {row["id"]: row for row in list_students(app_engine)}
        assert records[401]["hasAccount"] is False
        assert records[402]["hasAccount"] is True
        assert "authUserId" not in str(records)
        assert "student-status@example.test" not in str(records)
    finally:
        app_engine.dispose()

    direct_engine = create_engine(harness.app_url)
    try:
        with direct_engine.connect() as connection, connection.begin():
            connection.exec_driver_sql("SET LOCAL ROLE authenticated")
            connection.execute(
                text("SELECT set_config('request.jwt.claims', :claims, true)"),
                {"claims": f'{{"sub":"{administrator_auth}"}}'},
            )
            with pytest.raises(DBAPIError) as error:
                connection.execute(
                    text("SELECT * FROM public.app_student_account_status()")
                )
            assert getattr(error.value.orig, "sqlstate", None) == "42501"
    finally:
        direct_engine.dispose()
