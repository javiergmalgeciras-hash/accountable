from sqlalchemy import insert, select

from backend.app.services import accounts
from backend.app.services.students import create_student
from backend.app.tables import application_accounts

RESTORED_ACCOUNT_ID = "00000000-0000-4000-8000-000000000051"
RESTORED_AUTH_ID = "00000000-0000-4000-8000-000000000052"


def test_admin_relinks_restored_student_account_without_changing_internal_id(
    client, engine, fixed_clock, monkeypatch
):
    student = create_student(
        engine,
        {"name": "Alumna restaurada", "phone": "612345679", "groupIds": []},
    )
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id=RESTORED_ACCOUNT_ID,
                auth_user_id=None,
                student_id=student["id"],
                email="restaurada@example.test",
                role="student",
                active=False,
                must_change_password=True,
                created_at=fixed_clock,
            )
        )
    monkeypatch.setattr(
        accounts,
        "create_auth_user",
        lambda email, _password: {
            "auth_user_id": RESTORED_AUTH_ID,
            "email": email,
        },
    )

    response = client.post(
        f"/api/students/{student['id']}/account",
        json={
            "email": "RESTAURADA@example.test",
            "initialPassword": "synthetic-initial-password",
        },
    )

    assert response.status_code == 201
    assert response.json()["accountId"] == RESTORED_ACCOUNT_ID
    assert "synthetic-initial-password" not in response.text
    with engine.connect() as connection:
        row = (
            connection.execute(
                select(application_accounts).where(
                    application_accounts.c.id == RESTORED_ACCOUNT_ID
                )
            )
            .mappings()
            .one()
        )
    assert row["auth_user_id"] == RESTORED_AUTH_ID
    assert row["active"] is True
    assert row["must_change_password"] is True
