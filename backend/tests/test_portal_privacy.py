from datetime import datetime

from sqlalchemy import insert, select

from backend.app.seed import seed_data
from backend.app.tables import absences, session_students, sessions


def _other_student_session(engine) -> tuple[int, int]:
    with engine.begin() as connection:
        row = connection.execute(
            select(session_students.c.student_id, sessions.c.id, sessions.c.starts_at)
            .join(sessions, sessions.c.id == session_students.c.session_id)
            .where(
                session_students.c.student_id == 7,
                sessions.c.starts_at > datetime(2026, 11, 17, 12, 0),
                ~select(absences.c.id)
                .where(
                    absences.c.student_id == session_students.c.student_id,
                    absences.c.session_id == sessions.c.id,
                )
                .exists(),
            )
            .order_by(sessions.c.starts_at)
        ).first()
        assert row is not None
        absence_id = connection.execute(
            insert(absences)
            .values(
                student_id=row.student_id,
                session_id=row.id,
                registered_at=datetime(2026, 11, 17, 7, 0),
                status="accepted",
            )
            .returning(absences.c.id)
        ).scalar_one()
    return row.id, absence_id


def test_student_portal_only_returns_own_profile_and_aggregated_class_data(
    student_client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    response = student_client.get("/api/portal?studentId=7")

    assert response.status_code == 200
    result = response.json()
    assert result["student"] == {"id": 1, "name": "Alumna de prueba 01"}
    assert result["sessions"]
    assert all(
        "students" not in session and "phone" not in session
        for session in result["sessions"]
    )
    assert "Alumna de prueba 07" not in response.text
    assert "+34600000007" not in response.text


def test_student_cannot_read_or_mutate_another_students_records(
    student_client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    other_session_id, other_absence_id = _other_student_session(engine)

    assert student_client.get("/api/students/7").status_code == 403
    assert (
        student_client.get(
            f"/api/portal/absences/{other_absence_id}/recoveries"
        ).status_code
        == 404
    )
    assert (
        student_client.post(
            "/api/portal/recoveries",
            json={"absenceId": other_absence_id, "sessionId": other_session_id},
        ).status_code
        == 404
    )
    assert (
        student_client.post(
            "/api/portal/absences", json={"sessionId": other_session_id}
        ).status_code
        == 409
    )
