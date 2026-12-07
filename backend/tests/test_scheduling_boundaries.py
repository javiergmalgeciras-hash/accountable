from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from backend.app.services.common import DomainError
from backend.app.services.groups import create_group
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
