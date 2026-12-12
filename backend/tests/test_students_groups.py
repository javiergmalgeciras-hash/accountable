from datetime import date, datetime, timedelta
from itertools import count

import pytest
from sqlalchemy import insert, select, update

from backend.app.db_context import Actor
from backend.app.services.bookings import (
    eligible_recoveries,
    list_absences,
    register_absence,
)
from backend.app.services.calendar import enable_manual_session, set_calendar_day
from backend.app.services.common import DomainError
from backend.app.services.groups import create_group, list_groups
from backend.app.services.groups import update_group as _service_update_group
from backend.app.services.sessions import get_session, occupancy
from backend.app.services.students import (
    create_student as _service_create_student,
)
from backend.app.services.students import (
    deactivate_student as _service_deactivate_student,
)
from backend.app.services.students import (
    get_student,
)
from backend.app.services.students import (
    update_student as _service_update_student,
)
from backend.app.tables import (
    absences,
    application_accounts,
    audit_events,
    group_students,
    recoveries,
    session_students,
    sessions,
)

_test_phone_numbers = count(1)
_ADMIN_ACCOUNT_ID = "00000000-0000-4000-8000-000000000201"
_ADMIN_AUTH_ID = "00000000-0000-4000-8000-000000000101"


def _admin_actor(engine):
    with engine.begin() as connection:
        account_exists = connection.execute(
            select(application_accounts.c.id).where(
                application_accounts.c.id == _ADMIN_ACCOUNT_ID
            )
        ).first()
        if not account_exists:
            connection.execute(
                insert(application_accounts).values(
                    id=_ADMIN_ACCOUNT_ID,
                    auth_user_id=_ADMIN_AUTH_ID,
                    student_id=None,
                    email="admin@example.test",
                    role="administrator",
                    active=True,
                    must_change_password=False,
                    created_at=datetime(2026, 11, 17, 12, 0),
                )
            )
    return Actor(
        account_id=_ADMIN_ACCOUNT_ID,
        auth_user_id=_ADMIN_AUTH_ID,
        role="administrator",
        student_id=None,
        email="admin@example.test",
        active=True,
        must_change_password=False,
    )


def update_student(engine, student_id, payload):
    return _service_update_student(
        engine, student_id, payload, _admin_actor(engine), "Edición sintética de prueba"
    )


def update_group(engine, group_id, payload):
    return _service_update_group(
        engine,
        group_id,
        payload,
        audit_actor=_admin_actor(engine),
        audit_reason="Edición sintética de prueba",
    )


def deactivate_student(engine, student_id):
    return _service_deactivate_student(
        engine, student_id, _admin_actor(engine), "Baja de prueba"
    )


def create_student(engine, payload):
    values = {**payload}
    values.setdefault("phone", f"600000{next(_test_phone_numbers):03d}")
    return _service_create_student(engine, values)


def group_payload(**changes):
    values = {
        "name": "Reformer prueba",
        "level": "Inicial",
        "modality": "Reformer",
        "weekday": 1,
        "startTime": "09:00",
        "recurrence": "Semanal",
        "capacity": 2,
        "studentIds": [],
    }
    values.update(changes)
    return values


def test_student_crud_normalizes_required_phone_and_keeps_stable_group_references(
    engine,
):
    first = create_student(
        engine, {"name": " Ana   Pérez ", "phone": "600 123 456", "groupIds": []}
    )
    group = create_group(engine, group_payload(studentIds=[first["id"]]))
    attached = get_student(engine, first["id"])
    edited = update_student(
        engine,
        first["id"],
        {
            "name": "Ana Pérez García",
            "phone": "600 123 456",
            "groupIds": attached["groupIds"],
        },
    )
    assert first["id"] == edited["id"]
    assert first["phone"] == "+34600123456"
    assert edited["phone"] == "+34600123456"
    assert edited["groupIds"] == [group["id"]]
    with engine.connect() as conn:
        assert (
            conn.execute(
                select(group_students.c.student_id).where(
                    group_students.c.group_id == group["id"]
                )
            ).scalar_one()
            == first["id"]
        )
    assert deactivate_student(engine, first["id"])["active"] is False
    assert get_student(engine, first["id"])["active"] is False


def test_student_projection_reports_linked_account_without_exposing_auth_id(
    client, engine, fixed_clock
):
    unlinked = create_student(engine, {"name": "Sin acceso", "groupIds": []})
    linked = create_student(engine, {"name": "Con acceso", "groupIds": []})
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id="00000000-0000-4000-8000-000000000091",
                auth_user_id="00000000-0000-4000-8000-000000000092",
                student_id=linked["id"],
                email="linked@example.test",
                role="student",
                active=True,
                must_change_password=True,
                created_at=fixed_clock,
            )
        )

    response = client.get("/api/students")

    assert response.status_code == 200
    records = {row["id"]: row for row in response.json()}
    assert records[unlinked["id"]]["hasAccount"] is False
    assert records[linked["id"]]["hasAccount"] is True
    assert "authUserId" not in response.text
    assert "linked@example.test" not in response.text


def test_student_names_may_repeat_and_phone_is_required_and_unique(engine):
    first = create_student(
        engine, {"name": "María López", "phone": "600000111", "groupIds": []}
    )
    second = create_student(
        engine, {"name": "  MARÍA   LÓPEZ ", "phone": "600000112", "groupIds": []}
    )
    assert first["id"] != second["id"]
    with pytest.raises(DomainError, match="obligatorio"):
        _service_create_student(engine, {"name": "  ", "phone": "", "groupIds": []})
    with pytest.raises(DomainError, match="Ya existe"):
        _service_create_student(
            engine, {"name": "Otra alumna", "phone": "600 000 111", "groupIds": []}
        )


def test_student_update_allows_duplicate_name_but_rejects_phone_collision(engine):
    first = create_student(
        engine, {"name": "Ana", "phone": "600000201", "groupIds": []}
    )
    create_student(engine, {"name": "Bea", "phone": "600000202", "groupIds": []})
    changed = update_student(
        engine, first["id"], {"name": " Bea ", "phone": "600000203", "groupIds": []}
    )
    assert changed["name"] == "Bea"
    with pytest.raises(DomainError, match="Ya existe"):
        update_student(
            engine, first["id"], {"name": "Ana", "phone": "600000202", "groupIds": []}
        )
    assert get_student(engine, first["id"])["phone"] == "+34600000203"


def test_student_route_requires_reason_and_audits_profile_and_group_changes(
    client, engine
):
    student = create_student(engine, {"name": "Ana", "groupIds": []})
    group = create_group(engine, group_payload())
    payload = {
        "name": "Ana actualizada",
        "phone": "600000777",
        "groupIds": [group["id"]],
    }

    missing_reason = client.put(f"/api/students/{student['id']}", json=payload)
    assert missing_reason.status_code == 422

    response = client.put(
        f"/api/students/{student['id']}",
        json={**payload, "reason": "Corrección solicitada por el centro"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Ana actualizada"
    with engine.connect() as connection:
        event = (
            connection.execute(
                select(audit_events).where(
                    audit_events.c.entity_type == "student",
                    audit_events.c.entity_id == str(student["id"]),
                )
            )
            .mappings()
            .one()
        )
    assert event["action"] == "student_profile_corrected"
    assert event["reason"] == "Corrección solicitada por el centro"
    assert '"groupIds": []' in event["before_json"]
    assert f'"groupIds": [{group["id"]}]' in event["after_json"]


def test_group_route_requires_reason_and_audits_ordinary_edits(client, engine):
    group = create_group(engine, group_payload())
    payload = group_payload(name="Grupo actualizado")

    missing_reason = client.put(f"/api/groups/{group['id']}", json=payload)
    assert missing_reason.status_code == 422

    response = client.put(
        f"/api/groups/{group['id']}",
        json={**payload, "reason": "Actualización del horario"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Grupo actualizado"
    with engine.connect() as connection:
        event = (
            connection.execute(
                select(audit_events).where(
                    audit_events.c.entity_type == "group",
                    audit_events.c.entity_id == str(group["id"]),
                )
            )
            .mappings()
            .one()
        )
    assert event["action"] == "group_corrected"
    assert event["reason"] == "Actualización del horario"


def test_group_validates_capacity_and_assignment_references(engine):
    students_list = [
        create_student(engine, {"name": f"Alumna {index}", "groupIds": []})
        for index in range(3)
    ]
    with pytest.raises(DomainError, match="aforo"):
        create_group(
            engine,
            group_payload(
                studentIds=[item["id"] for item in students_list], capacity=2
            ),
        )
    with pytest.raises(DomainError, match="no están disponibles"):
        create_group(engine, group_payload(studentIds=[987654]))
    group = create_group(engine, group_payload(studentIds=[students_list[0]["id"]]))
    assert group["level"] == "Inicial"
    assert group["modality"] == "Reformer"
    assert group["recurrence"] == "Semanal"
    assert len(list_groups(engine)) == 1
    with pytest.raises(DomainError, match="aforo"):
        update_group(
            engine,
            group["id"],
            group_payload(
                capacity=1, studentIds=[item["id"] for item in students_list[:2]]
            ),
        )


def test_group_edit_can_reduce_capacity_and_remove_students_together(engine):
    members = [
        create_student(engine, {"name": f"Aforo {index}", "groupIds": []})
        for index in range(3)
    ]
    group = create_group(
        engine,
        group_payload(capacity=3, studentIds=[student["id"] for student in members]),
    )

    updated = update_group(
        engine,
        group["id"],
        group_payload(
            capacity=2, studentIds=[student["id"] for student in members[:2]]
        ),
    )

    assert updated["capacity"] == 2
    assert set(updated["studentIds"]) == {student["id"] for student in members[:2]}
    with engine.connect() as conn:
        future_ids = (
            conn.execute(
                select(sessions.c.id).where(sessions.c.group_id == group["id"])
            )
            .scalars()
            .all()
        )
    assert future_ids
    assert all(occupancy(engine, session_id) == (2, 2) for session_id in future_ids)


def test_group_assignment_cannot_exceed_a_full_group(engine):
    members = [
        create_student(engine, {"name": f"Pilates {index}", "groupIds": []})
        for index in range(3)
    ]
    create_group(
        engine,
        group_payload(
            name="Completo", capacity=2, studentIds=[members[0]["id"], members[1]["id"]]
        ),
    )
    with pytest.raises(DomainError, match="plazas disponibles"):
        update_student(engine, members[2]["id"], {"name": "Pilates 2", "groupIds": [1]})


def test_duplicate_ids_do_not_bypass_group_or_active_student_validation(engine):
    members = [
        create_student(engine, {"name": f"Duplicada {index}", "groupIds": []})
        for index in range(2)
    ]
    group = create_group(
        engine,
        group_payload(
            name="Grupo completo",
            capacity=2,
            studentIds=[item["id"] for item in members],
        ),
    )

    with pytest.raises(DomainError, match="plazas disponibles"):
        create_student(
            engine, {"name": "Alumna extra", "groupIds": [group["id"], group["id"]]}
        )

    inactive = create_student(engine, {"name": "Alumna de baja", "groupIds": []})
    deactivate_student(engine, inactive["id"])
    with pytest.raises(DomainError, match="no están disponibles"):
        create_group(
            engine,
            group_payload(
                name="Grupo con baja", studentIds=[inactive["id"], inactive["id"]]
            ),
        )


def test_assignment_rejects_a_full_future_session_even_if_group_has_capacity(
    engine, fixed_clock
):
    student = create_student(engine, {"name": "Alumna asignada", "groupIds": []})
    group = create_group(engine, group_payload(capacity=3, studentIds=[student["id"]]))
    with engine.begin() as conn:
        session_id = conn.execute(
            select(sessions.c.id)
            .where(
                sessions.c.group_id == group["id"], sessions.c.starts_at > fixed_clock
            )
            .order_by(sessions.c.starts_at)
            .limit(1)
        ).scalar_one()
        conn.execute(
            update(sessions).where(sessions.c.id == session_id).values(capacity=1)
        )

    with pytest.raises(DomainError, match="sesión futura no tiene plazas"):
        create_student(engine, {"name": "Alumna nueva", "groupIds": [group["id"]]})


def test_future_manual_session_rosters_are_protected_by_group_edits_and_deactivation(
    engine, fixed_clock
):
    day = fixed_clock.date() + timedelta(days=1)
    set_calendar_day(engine, day, {"isNonWorking": True, "note": "Festivo"})
    first = create_student(engine, {"name": "Alumna manual", "groupIds": []})
    group = create_group(engine, group_payload(studentIds=[first["id"]]))
    manual = enable_manual_session(
        engine,
        {
            "groupId": group["id"],
            "startsAt": (fixed_clock + timedelta(days=1))
            .replace(hour=12, minute=15)
            .isoformat(),
        },
    )
    assert manual["startsAt"].startswith(f"{day.isoformat()}T12:15")
    assert occupancy(engine, manual["id"])[0] == 1

    update_student(engine, first["id"], {"name": first["name"], "groupIds": []})
    assert occupancy(engine, manual["id"])[0] == 0

    update_student(
        engine, first["id"], {"name": first["name"], "groupIds": [group["id"]]}
    )
    update_group(engine, group["id"], group_payload(studentIds=[]))
    assert occupancy(engine, manual["id"])[0] == 1

    update_group(engine, group["id"], group_payload(studentIds=[first["id"]]))
    deactivate_student(engine, first["id"])
    assert occupancy(engine, manual["id"])[0] == 0
    with engine.connect() as conn:
        assert (
            conn.execute(
                select(session_students.c.student_id).where(
                    session_students.c.session_id == manual["id"]
                )
            ).first()
            is None
        )


def test_group_creation_generates_six_weeks_of_concrete_sessions(engine):
    group = create_group(engine, group_payload())
    with engine.connect() as conn:
        generated = conn.execute(
            select(sessions.c.id).where(sessions.c.group_id == group["id"])
        ).all()
    assert 5 <= len(generated) <= 7


def test_student_group_removal_preserves_future_roster_for_accepted_absence(
    engine, fixed_clock
):
    student = create_student(engine, {"name": "Alumna ausente", "groupIds": []})
    group = create_group(engine, group_payload(studentIds=[student["id"]]))
    with engine.connect() as conn:
        session_id, starts_at = conn.execute(
            select(sessions.c.id, sessions.c.starts_at)
            .where(
                sessions.c.group_id == group["id"], sessions.c.starts_at > fixed_clock
            )
            .order_by(sessions.c.starts_at)
        ).first()

    register_absence(engine, student["id"], session_id, starts_at - timedelta(hours=24))
    update_student(engine, student["id"], {"name": student["name"], "groupIds": []})

    assert occupancy(engine, session_id) == (0, group["capacity"])
    with engine.connect() as conn:
        assert (
            conn.execute(
                select(session_students.c.student_id).where(
                    session_students.c.session_id == session_id,
                    session_students.c.student_id == student["id"],
                )
            ).scalar_one()
            == student["id"]
        )


def test_group_weekly_schedule_stores_per_day_durations_and_generates_sessions(
    engine, fixed_clock
):
    schedule = [
        {"weekday": 0, "startTime": "09:00", "durationMinutes": 60},
        {"weekday": 2, "startTime": "11:00", "durationMinutes": 75},
        {"weekday": 4, "startTime": "17:00", "durationMinutes": 45},
    ]
    group = create_group(engine, group_payload(weeklySchedule=schedule, capacity=4))

    assert group["weeklySchedule"] == schedule
    with engine.connect() as conn:
        generated = conn.execute(
            select(sessions.c.starts_at, sessions.c.duration_minutes).where(
                sessions.c.group_id == group["id"]
            )
        ).all()
    expected = {item["weekday"]: item for item in schedule}
    assert generated
    for starts_at, duration in generated:
        rule = expected[starts_at.weekday()]
        assert starts_at.strftime("%H:%M") == rule["startTime"]
        assert duration == rule["durationMinutes"]
        assert starts_at > fixed_clock
    assert all(
        any(row.starts_at.weekday() == day for row in generated) for day in expected
    )


def test_group_edit_preserves_sessions_referenced_by_absence_and_recovery(
    engine, fixed_clock
):
    student = create_student(engine, {"name": "Alumna reservada", "groupIds": []})
    group = create_group(
        engine,
        group_payload(
            weekday=2, startTime="09:00", capacity=4, studentIds=[student["id"]]
        ),
    )
    with engine.begin() as conn:
        future = conn.execute(
            select(sessions.c.id, sessions.c.starts_at, sessions.c.duration_minutes)
            .where(
                sessions.c.group_id == group["id"], sessions.c.starts_at > fixed_clock
            )
            .order_by(sessions.c.starts_at)
        ).all()
        original, recovery_target = future[:2]
        absence_id = conn.execute(
            insert(absences).values(
                student_id=student["id"],
                session_id=original.id,
                registered_at=original.starts_at - timedelta(hours=30),
                status="accepted",
            )
        ).inserted_primary_key[0]
        conn.execute(
            insert(recoveries).values(
                absence_id=absence_id,
                session_id=recovery_target.id,
                confirmed_at=fixed_clock,
                status="confirmed",
            )
        )

    update_group(
        engine,
        group["id"],
        group_payload(
            weekday=2,
            startTime="11:00",
            weeklySchedule=[
                {"weekday": 2, "startTime": "11:00", "durationMinutes": 60}
            ],
            capacity=4,
            studentIds=[student["id"]],
        ),
    )

    with engine.connect() as conn:
        preserved = conn.execute(
            select(sessions.c.id, sessions.c.starts_at, sessions.c.duration_minutes)
            .where(sessions.c.id.in_([original.id, recovery_target.id]))
            .order_by(sessions.c.id)
        ).all()
        new_occurrence = conn.execute(
            select(sessions.c.id, sessions.c.duration_minutes).where(
                sessions.c.group_id == group["id"],
                sessions.c.starts_at == original.starts_at.replace(hour=11),
            )
        ).first()
        recovery = conn.execute(
            select(recoveries.c.session_id).where(recoveries.c.absence_id == absence_id)
        ).scalar_one()
        absence_session = conn.execute(
            select(absences.c.session_id).where(absences.c.id == absence_id)
        ).scalar_one()

    assert [(row.id, row.starts_at, row.duration_minutes) for row in preserved] == [
        (original.id, original.starts_at, original.duration_minutes),
        (
            recovery_target.id,
            recovery_target.starts_at,
            recovery_target.duration_minutes,
        ),
    ]
    assert new_occurrence is not None
    assert new_occurrence.duration_minutes == 60
    assert absence_session == original.id
    assert recovery == recovery_target.id


def test_group_edit_keeps_manual_session_date_capacity_and_roster(engine, fixed_clock):
    student = create_student(engine, {"name": "Alumna clase manual", "groupIds": []})
    group = create_group(
        engine,
        group_payload(
            weekday=3,
            startTime="09:00",
            weeklySchedule=[
                {"weekday": 3, "startTime": "09:00", "durationMinutes": 60}
            ],
            capacity=4,
            studentIds=[student["id"]],
        ),
    )
    set_calendar_day(engine, date(2026, 11, 18), {"isNonWorking": True})
    manual = enable_manual_session(
        engine, {"groupId": group["id"], "startsAt": "2026-11-18T10:00"}
    )

    update_group(
        engine,
        group["id"],
        group_payload(
            name="Grupo actualizado",
            weekday=4,
            startTime="11:00",
            weeklySchedule=[
                {"weekday": 4, "startTime": "11:00", "durationMinutes": 45}
            ],
            capacity=5,
            studentIds=[student["id"]],
        ),
    )

    preserved = get_session(engine, manual["id"])
    assert preserved["startsAt"].startswith("2026-11-18T10:00:00")
    assert preserved["durationMinutes"] is None
    assert preserved["capacity"] == 4
    assert preserved["manual"] is True
    assert [row["id"] for row in preserved["students"]] == [student["id"]]


def test_group_level_and_modality_edits_keep_recovery_compatibility_for_existing_session(
    engine, fixed_clock
):
    student = create_student(engine, {"name": "Alumna con ausencia", "groupIds": []})
    origin_group = create_group(
        engine,
        group_payload(
            name="Grupo origen",
            weekday=3,
            startTime="09:00",
            weeklySchedule=[
                {"weekday": 3, "startTime": "09:00", "durationMinutes": 60}
            ],
            level="Inicial",
            modality="Reformer",
            capacity=4,
            studentIds=[student["id"]],
        ),
    )
    target_group = create_group(
        engine,
        group_payload(
            name="Grupo compatible",
            weekday=3,
            startTime="11:00",
            weeklySchedule=[
                {"weekday": 3, "startTime": "11:00", "durationMinutes": 60}
            ],
            level="Inicial",
            modality="Reformer",
            capacity=4,
        ),
    )
    with engine.connect() as conn:
        origin_id, origin_start = conn.execute(
            select(sessions.c.id, sessions.c.starts_at)
            .where(
                sessions.c.group_id == origin_group["id"],
                sessions.c.starts_at > fixed_clock,
            )
            .order_by(sessions.c.starts_at)
        ).first()
        target_id = conn.execute(
            select(sessions.c.id).where(
                sessions.c.group_id == target_group["id"],
                sessions.c.starts_at == origin_start.replace(hour=11),
            )
        ).scalar_one()

    absence = register_absence(engine, student["id"], origin_id, fixed_clock)
    update_group(
        engine,
        origin_group["id"],
        group_payload(
            name="Grupo origen",
            weekday=3,
            startTime="09:00",
            weeklySchedule=[
                {"weekday": 3, "startTime": "09:00", "durationMinutes": 60}
            ],
            level="Avanzado",
            modality="Suelo",
            capacity=4,
            studentIds=[student["id"]],
        ),
    )

    origin_session = get_session(engine, origin_id)
    absence_record = next(
        item for item in list_absences(engine) if item["id"] == absence["id"]
    )
    options = eligible_recoveries(engine, absence["id"])

    assert origin_session["group"]["level"] == "Inicial"
    assert origin_session["group"]["modality"] == "Reformer"
    assert absence_record["level"] == "Inicial"
    assert absence_record["modality"] == "Reformer"
    assert target_id in {option["id"] for option in options}


def test_group_edit_rolls_back_roster_change_that_overbooks_confirmed_recovery(
    engine, fixed_clock
):
    students_list = [
        create_student(engine, {"name": f"Reserva {index}", "groupIds": []})
        for index in range(3)
    ]
    first_id, second_id, replacement_id = [student["id"] for student in students_list]
    group = create_group(
        engine,
        group_payload(
            weekday=2, startTime="09:00", capacity=3, studentIds=[first_id, second_id]
        ),
    )
    with engine.begin() as conn:
        future = conn.execute(
            select(sessions.c.id, sessions.c.starts_at)
            .where(
                sessions.c.group_id == group["id"], sessions.c.starts_at > fixed_clock
            )
            .order_by(sessions.c.starts_at)
        ).all()
        original, target = future[:2]
        absence_ids = []
        for row in (original, target):
            absence_ids.append(
                conn.execute(
                    insert(absences).values(
                        student_id=first_id,
                        session_id=row.id,
                        registered_at=row.starts_at - timedelta(hours=30),
                        status="accepted",
                    )
                ).inserted_primary_key[0]
            )
        conn.execute(
            insert(session_students).values(
                session_id=target.id, student_id=replacement_id
            )
        )
        conn.execute(
            insert(recoveries).values(
                absence_id=absence_ids[0],
                session_id=target.id,
                confirmed_at=fixed_clock,
                status="confirmed",
            )
        )

    with pytest.raises(DomainError, match="aforo no puede quedar por debajo"):
        update_group(
            engine,
            group["id"],
            group_payload(
                weekday=2,
                startTime="09:00",
                capacity=2,
                studentIds=[second_id, replacement_id],
            ),
        )

    with engine.connect() as conn:
        current_members = (
            conn.execute(
                select(group_students.c.student_id).where(
                    group_students.c.group_id == group["id"]
                )
            )
            .scalars()
            .all()
        )
        target_roster = (
            conn.execute(
                select(session_students.c.student_id).where(
                    session_students.c.session_id == target.id
                )
            )
            .scalars()
            .all()
        )
    assert set(current_members) == {first_id, second_id}
    assert set(target_roster) == {first_id, second_id, replacement_id}
