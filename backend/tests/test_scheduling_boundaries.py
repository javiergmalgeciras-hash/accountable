from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from backend.app.services.calendar import enable_manual_session, set_calendar_day
from backend.app.services.common import DomainError
from backend.app.services.groups import create_group
from backend.app.services.quick_absence import list_eligible_sessions
from backend.app.services.sessions import list_sessions
from backend.app.services.students import create_student
from backend.app.tables import groups, sessions


def _group_payload(**changes):
    payload = {
        "name": "Horario de prueba",
        "level": "Inicial",
        "modality": "Mat",
        "weeklySchedule": [{"weekday": 3, "startTime": "10:00", "durationMinutes": 50}],
        "recurrence": "Semanal",
        "capacity": 8,
        "studentIds": [],
    }
    payload.update(changes)
    return payload


def test_manual_session_non_string_datetime_error_uses_valid_utf8(engine):
    group = create_group(engine, _group_payload())

    with pytest.raises(DomainError) as error:
        enable_manual_session(engine, {"groupId": group["id"], "startsAt": None})

    assert str(error.value) == "Indica una fecha y hora válidas para la sesión."


def test_one_off_class_creates_exactly_one_distinguishable_session(engine, fixed_clock):
    selected_day = fixed_clock.date() + timedelta(days=9)
    group = create_group(
        engine,
        _group_payload(
            recurrence="Puntual",
            oneOffDate=selected_day.isoformat(),
            weeklySchedule=[
                {
                    "weekday": selected_day.weekday(),
                    "startTime": "11:15",
                    "durationMinutes": 55,
                }
            ],
        ),
    )

    assert group["recurrence"] == "Puntual"
    assert group["oneOffDate"] == selected_day.isoformat()
    generated = list_sessions(engine, selected_day, selected_day, group["id"])
    assert len(generated) == 1
    assert generated[0]["startsAt"].startswith(f"{selected_day.isoformat()}T11:15")
    assert generated[0]["group"]["recurrence"] == "Puntual"
    assert "Clase puntual" in generated[0]["labels"]


def test_recurrence_end_date_is_inclusive_and_stops_future_sessions(
    engine, fixed_clock
):
    end_day = fixed_clock.date() + timedelta(days=9)
    group = create_group(
        engine,
        _group_payload(
            endDate=end_day.isoformat(),
            weeklySchedule=[
                {"weekday": 3, "startTime": "10:00", "durationMinutes": 50}
            ],
        ),
    )
    with engine.connect() as connection:
        group_row = connection.execute(
            select(groups.c.end_date).where(groups.c.id == group["id"])
        ).scalar_one()
    assert group_row == end_day

    window = list_sessions(
        engine, fixed_clock.date(), fixed_clock.date() + timedelta(days=42), group["id"]
    )
    session_days = {datetime.fromisoformat(item["startsAt"]).date() for item in window}
    assert session_days == {fixed_clock.date() + timedelta(days=2), end_day}


def test_quick_absence_only_lists_selected_students_classes_with_notice(
    engine, fixed_clock
):
    selected = create_student(
        engine, {"name": "Alumna seleccionada", "phone": "612345678", "groupIds": []}
    )
    other = create_student(
        engine, {"name": "Otro alumno", "phone": "612345679", "groupIds": []}
    )
    selected_group = create_group(
        engine,
        _group_payload(
            name="Grupo de la elegida",
            studentIds=[selected["id"]],
            weeklySchedule=[
                {"weekday": 2, "startTime": "10:00", "durationMinutes": 50},
                {"weekday": 3, "startTime": "10:00", "durationMinutes": 50},
            ],
        ),
    )
    create_group(
        engine,
        _group_payload(
            name="Grupo de otro alumno",
            studentIds=[other["id"]],
            weeklySchedule=[
                {"weekday": 4, "startTime": "10:00", "durationMinutes": 50}
            ],
        ),
    )

    candidates = list_eligible_sessions(engine, selected["id"])

    assert candidates
    assert {item["group"]["id"] for item in candidates} == {selected_group["id"]}
    starts = [
        datetime.fromisoformat(item["startsAt"]).replace(tzinfo=None)
        for item in candidates
    ]
    assert all(start >= fixed_clock + timedelta(hours=24) for start in starts)
    assert fixed_clock + timedelta(days=1, hours=-2) not in starts


def test_quick_absence_endpoint_denies_student_accounts(student_client):
    response = student_client.get("/api/sessions/quick-absence?student_id=1")

    assert response.status_code == 403


def test_quick_absence_endpoint_returns_selected_students_eligible_sessions(
    client, engine
):
    student = create_student(
        engine, {"name": "Alumna rápida", "phone": "612345677", "groupIds": []}
    )
    group = create_group(
        engine,
        _group_payload(name="Grupo de ausencia rápida", studentIds=[student["id"]]),
    )

    response = client.get(
        "/api/sessions/quick-absence", params={"student_id": student["id"]}
    )

    assert response.status_code == 200
    candidates = response.json()
    assert candidates
    assert {item["group"]["id"] for item in candidates} == {group["id"]}


def test_holiday_does_not_remove_a_recurrent_session(engine, fixed_clock):
    group = create_group(engine, _group_payload())
    session_day = fixed_clock.date() + timedelta(days=2)
    set_calendar_day(
        engine,
        session_day,
        {"isNonWorking": True, "note": "Festivo de prueba"},
    )

    sessions_on_holiday = list_sessions(engine, session_day, session_day, group["id"])

    assert len(sessions_on_holiday) == 1
    assert sessions_on_holiday[0]["startsAt"].startswith(session_day.isoformat())


def test_individual_and_group_capacity_invariants_are_enforced(engine):
    student = create_student(
        engine,
        {"name": "Alumna individual", "phone": "612345678", "groupIds": []},
    )
    individual = create_group(
        engine,
        _group_payload(
            name="Clase individual",
            classType="individual",
            capacity=1,
            studentIds=[student["id"]],
        ),
    )
    assert individual["classType"] == "individual"
    with engine.connect() as connection:
        types = (
            connection.execute(
                select(sessions.c.class_type).where(
                    sessions.c.group_id == individual["id"]
                )
            )
            .scalars()
            .all()
        )
    assert types and set(types) == {"individual"}

    with pytest.raises(DomainError, match="aforo 1"):
        create_group(
            engine,
            _group_payload(
                name="Grupo con aforo individual",
                classType="group",
                capacity=1,
            ),
        )


def test_one_off_class_requires_a_date_and_single_time(engine):
    with pytest.raises(DomainError, match="fecha de la clase puntual"):
        create_group(engine, _group_payload(recurrence="Puntual"))

    with pytest.raises(DomainError, match="único horario"):
        create_group(
            engine,
            _group_payload(
                recurrence="Puntual",
                oneOffDate="2026-11-26",
                weeklySchedule=[
                    {"weekday": 1, "startTime": "09:00", "durationMinutes": 60},
                    {"weekday": 3, "startTime": "10:00", "durationMinutes": 50},
                ],
            ),
        )

    with pytest.raises(DomainError, match="fecha final solo corresponde"):
        create_group(
            engine,
            _group_payload(
                recurrence="Puntual",
                oneOffDate="2026-11-26",
                endDate="2026-12-01",
            ),
        )
