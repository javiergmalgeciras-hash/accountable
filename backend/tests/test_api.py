from datetime import datetime, timedelta

from sqlalchemy import select

from backend.app.seed import seed_data
from backend.app.services.common import as_local
from backend.app.services.sessions import get_session
from backend.app.tables import absences


def test_health_and_local_json_api(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "mode": "local"}
    student = client.post(
        "/api/students",
        json={"name": "Irene Ejemplo", "phone": "612 345 678", "groupIds": []},
    )
    assert student.status_code == 201
    assert student.json()["phone"] == "+34612345678"
    assert (
        client.get(f"/api/students/{student.json()['id']}").json()["name"]
        == "Irene Ejemplo"
    )
    same_name = client.post(
        "/api/students",
        json={"name": " IRENE   EJEMPLO ", "phone": "+34612345679", "groupIds": []},
    )
    assert same_name.status_code == 201
    duplicate_phone = client.post(
        "/api/students",
        json={"name": "Otra alumna", "phone": "612345678", "groupIds": []},
    )
    assert duplicate_phone.status_code == 409
    assert "teléfono" in duplicate_phone.json()["detail"]


def test_student_creation_rejects_account_fields_instead_of_ignoring_them(client):
    initial_password = "must-not-be-ignored-or-returned"
    response = client.post(
        "/api/students",
        json={
            "name": "Alumna sin cuenta",
            "phone": "612345670",
            "groupIds": [],
            "email": "student@example.test",
            "initialPassword": initial_password,
        },
    )

    assert response.status_code == 422
    assert initial_password not in response.text
    assert client.get("/api/students").json() == []


def test_group_api_accepts_independent_weekday_durations_and_returns_generated_intervals(
    client, fixed_clock
):
    schedule = [
        {"weekday": 0, "startTime": "09:00", "durationMinutes": 60},
        {"weekday": 2, "startTime": "11:00", "durationMinutes": 75},
        {"weekday": 4, "startTime": "17:00", "durationMinutes": 45},
    ]
    response = client.post(
        "/api/groups",
        json={
            "name": "Reformer días alternos",
            "level": "Inicial",
            "modality": "Reformer",
            "weeklySchedule": schedule,
            "recurrence": "Semanal",
            "capacity": 8,
            "studentIds": [],
        },
    )

    assert response.status_code == 201
    group = response.json()
    assert group["weeklySchedule"] == schedule
    start = fixed_clock.date().isoformat()
    end = (fixed_clock.date() + timedelta(days=42)).isoformat()
    generated = client.get(
        "/api/sessions", params={"start": start, "end": end, "group_id": group["id"]}
    )
    assert generated.status_code == 200
    intervals = {
        (
            datetime.fromisoformat(item["startsAt"]).weekday(),
            item["startsAt"][11:16],
            item["durationMinutes"],
        )
        for item in generated.json()
    }
    assert all(
        (item["weekday"], item["startTime"], item["durationMinutes"]) in intervals
        for item in schedule
    )


def test_api_lists_seeded_day_and_groups(client, engine, fixed_clock):
    seed_data(engine)
    today = fixed_clock.date().isoformat()
    agenda = client.get("/api/sessions", params={"start": today, "end": today})
    assert agenda.status_code == 200
    assert agenda.json()
    session = agenda.json()[0]
    assert {
        "occupancy",
        "freeSeats",
        "capacity",
        "group",
        "students",
        "absences",
        "recoveries",
    } <= session.keys()
    assert session["occupancy"] <= session["capacity"]
    groups = client.get("/api/groups").json()
    assert any(
        group["level"] and group["modality"] and group["recurrence"] for group in groups
    )


def test_api_rejects_absence_outside_notice_window(client, engine, fixed_clock):
    seed_data(engine)
    start_day = fixed_clock.date()
    end_day = start_day + timedelta(days=1)
    near_sessions = client.get(
        "/api/sessions",
        params={"start": start_day.isoformat(), "end": end_day.isoformat()},
    ).json()
    now = fixed_clock
    near = next(
        item
        for item in near_sessions
        if item["group"]["name"] == "Suelo intermedio"
        and not item["absences"]
        and timedelta()
        < as_local(datetime.fromisoformat(item["startsAt"])) - now
        < timedelta(hours=24)
    )
    with engine.connect() as connection:
        previously_notified = set(
            connection.execute(
                select(absences.c.student_id).where(absences.c.session_id == near["id"])
            )
            .scalars()
            .all()
        )
    student_id = next(
        student["id"]
        for student in near["students"]
        if student["id"] not in previously_notified
    )
    before = near["occupancy"]
    response = client.post(
        "/api/absences", json={"studentId": student_id, "sessionId": near["id"]}
    )
    assert response.status_code == 422
    assert "24 horas" in response.json()["detail"]
    assert get_session(engine, near["id"])["occupancy"] == before


def test_search_matches_students_and_groups_case_insensitively(client, engine):
    seed_data(engine)
    phone_matches = client.get("/api/students", params={"q": "600 000 007"})
    assert phone_matches.status_code == 200
    assert [student["name"] for student in phone_matches.json()] == [
        "Alumna de prueba 07"
    ]
    group_matches = client.get("/api/groups", params={"q": "REFORMER AVANZADO"})
    assert group_matches.status_code == 200
    assert [group["name"] for group in group_matches.json()] == [
        "Reformer avanzado",
        "Reformer avanzado tarde",
    ]


def test_quick_absence_only_lists_selected_students_future_classes(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    response = client.get("/api/students/1/sessions")
    assert response.status_code == 200
    sessions = response.json()
    assert sessions
    assert all(
        as_local(datetime.fromisoformat(session["startsAt"])) > fixed_clock
        for session in sessions
    )
    assert all(
        any(student["id"] == 1 for student in session["students"])
        for session in sessions
    )
    assert all(
        not any(absence["studentId"] == 1 for absence in session["absences"])
        for session in sessions
    )
