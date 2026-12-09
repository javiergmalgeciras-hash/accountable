from datetime import datetime

from sqlalchemy import delete, insert, select

from backend.app.database import get_engine
from backend.app.tables import application_accounts, students

_ACCOUNTS = (
    {
        "id": "00000000-0000-4000-8000-000000000201",
        "auth_user_id": "00000000-0000-4000-8000-000000000101",
        "student_id": None,
        "email": "admin@example.test",
        "role": "administrator",
        "must_change_password": False,
    },
    {
        "id": "00000000-0000-4000-8000-000000000202",
        "auth_user_id": "00000000-0000-4000-8000-000000000102",
        "student_id": 1,
        "email": "student@example.test",
        "role": "student",
        "must_change_password": False,
    },
    {
        "id": "00000000-0000-4000-8000-000000000203",
        "auth_user_id": "00000000-0000-4000-8000-000000000103",
        "student_id": 2,
        "email": "pending@example.test",
        "role": "student",
        "must_change_password": True,
    },
    {
        "id": "00000000-0000-4000-8000-000000000204",
        "auth_user_id": "00000000-0000-4000-8000-000000000104",
        "student_id": None,
        "email": "pending-admin@example.test",
        "role": "administrator",
        "must_change_password": True,
    },
)


def main() -> None:
    engine = get_engine()
    with engine.begin() as connection:
        student_ids = [record["student_id"] for record in _ACCOUNTS if record["student_id"]]
        if len(
            connection.execute(
                select(students.c.id).where(students.c.id.in_(student_ids))
            ).all()
        ) != len(student_ids):
            raise RuntimeError("La semilla E2E no creó las fichas sintéticas requeridas.")
        connection.execute(
            delete(application_accounts).where(
                application_accounts.c.id.in_([record["id"] for record in _ACCOUNTS])
            )
        )
        now = datetime.now().astimezone().replace(tzinfo=None)
        connection.execute(
            insert(application_accounts),
            [
                {
                    **record,
                    "active": True,
                    "created_at": now,
                }
                for record in _ACCOUNTS
            ],
        )
    engine.dispose()


if __name__ == "__main__":
    main()
