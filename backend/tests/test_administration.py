import json
from datetime import date

from sqlalchemy import insert, select

from backend.app.services import accounts, bookings
from backend.app.services.groups import create_group
from backend.app.services.sessions import list_sessions
from backend.app.services.students import create_student
from backend.app.tables import application_accounts, audit_events, group_students


def _group_payload(**changes):
    values = {
        "name": "Grupo de prueba",
        "level": "Inicial",
        "modality": "Reformer",
        "weekday": 1,
        "startTime": "09:00",
        "recurrence": "Semanal",
        "capacity": 3,
        "studentIds": [],
    }
    return {**values, **changes}


def test_admin_search_matches_students_and_groups_partially(client, engine):
    student = create_student(
        engine, {"name": "Ada Pilates", "phone": "612345678", "groupIds": []}
    )
    group = create_group(engine, _group_payload(name="Reformer Inicial"))

    by_name = client.get("/api/admin/search", params={"q": "aDa"})
    by_phone = client.get("/api/admin/search", params={"q": "123456"})
    by_group = client.get("/api/admin/search", params={"q": "REFORM"})

    assert by_name.status_code == by_phone.status_code == by_group.status_code == 200
    assert [item["id"] for item in by_name.json()["students"]] == [student["id"]]
    assert [item["id"] for item in by_phone.json()["students"]] == [student["id"]]
    assert [item["id"] for item in by_group.json()["groups"]] == [group["id"]]


def test_student_cannot_use_administrator_search(student_client):
    response = student_client.get("/api/admin/search", params={"q": "Ada"})
    assert response.status_code == 403


def test_student_cannot_read_administrative_correction_records(student_client):
    response = student_client.get("/api/admin/correction-records")
    assert response.status_code == 403


def test_correction_records_link_unbooked_absences_and_future_recoveries(
    client, engine
):
    student = create_student(
        engine, {"name": "Alumna corregible", "phone": "612345678", "groupIds": []}
    )
    origin_group = create_group(
        engine,
        _group_payload(
            name="Clase original",
            recurrence="Puntual",
            oneOffDate="2026-11-19",
            startTime="09:00",
            studentIds=[student["id"]],
        ),
    )
    destination_group = create_group(
        engine,
        _group_payload(
            name="Clase destino",
            recurrence="Puntual",
            oneOffDate="2026-11-20",
            startTime="10:00",
        ),
    )
    origin = list_sessions(
        engine, date(2026, 11, 19), date(2026, 11, 19), origin_group["id"]
    )[0]
    destination = list_sessions(
        engine,
        date(2026, 11, 20),
        date(2026, 11, 20),
        destination_group["id"],
    )[0]
    absence = bookings.register_absence(engine, student["id"], origin["id"])

    unbooked = client.get("/api/admin/correction-records")
    assert unbooked.status_code == 200
    assert unbooked.json()["absences"] == [
        {
            "id": absence["id"],
            "studentId": student["id"],
            "studentName": "Alumna corregible",
            "sessionId": origin["id"],
            "sessionStartsAt": origin["startsAt"],
            "durationMinutes": origin["durationMinutes"],
            "classType": "group",
            "groupName": "Clase original",
            "entitlementStatus": "available",
            "deadline": "2026-11-26",
        }
    ]
    assert unbooked.json()["recoveries"] == []

    booking = bookings.book_recovery(engine, absence["id"], destination["id"])
    booked = client.get("/api/admin/correction-records")
    assert booked.status_code == 200
    assert booked.json()["absences"] == []
    assert booked.json()["recoveries"] == [
        {
            "id": booking["id"],
            "absenceId": absence["id"],
            "studentId": student["id"],
            "studentName": "Alumna corregible",
            "sessionId": destination["id"],
            "sessionStartsAt": destination["startsAt"],
            "durationMinutes": destination["durationMinutes"],
            "classType": "group",
            "groupName": "Clase destino",
            "originStartsAt": origin["startsAt"],
            "originDurationMinutes": origin["durationMinutes"],
            "originClassType": "group",
            "deadline": "2026-11-26",
        }
    ]


def test_profile_correction_preserves_account_link_and_audits_changes(
    client, engine, fixed_clock
):
    student = create_student(
        engine, {"name": "Antes", "phone": "612345678", "groupIds": []}
    )
    account_id = "00000000-0000-4000-8000-000000000091"
    auth_id = "00000000-0000-4000-8000-000000000092"
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id=account_id,
                auth_user_id=auth_id,
                student_id=student["id"],
                email="alumna@example.test",
                role="student",
                active=True,
                must_change_password=False,
                created_at=fixed_clock,
            )
        )

    response = client.put(
        f"/api/admin/students/{student['id']}/profile",
        json={
            "name": "Después",
            "phone": "600 111 222",
            "reason": "Corrección de contacto",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": student["id"],
        "name": "Después",
        "phone": "+34600111222",
    }
    with engine.connect() as connection:
        account = (
            connection.execute(
                select(application_accounts).where(
                    application_accounts.c.student_id == student["id"]
                )
            )
            .mappings()
            .one()
        )
        audit = connection.execute(select(audit_events)).mappings().one()
    assert account["id"] == account_id
    assert account["auth_user_id"] == auth_id
    assert audit["reason"] == "Corrección de contacto"
    assert json.loads(audit["before_json"]) == {
        "id": student["id"],
        "name": "Antes",
        "phone": "+34612345678",
    }
    assert json.loads(audit["after_json"])["id"] == student["id"]


def test_profile_correction_duplicate_phone_rolls_back_without_audit(client, engine):
    first = create_student(
        engine, {"name": "Primera", "phone": "612345678", "groupIds": []}
    )
    second = create_student(
        engine, {"name": "Segunda", "phone": "612345679", "groupIds": []}
    )

    response = client.put(
        f"/api/admin/students/{second['id']}/profile",
        json={
            "name": "Cambio no aplicado",
            "phone": first["phone"],
            "reason": "Prueba de unicidad",
        },
    )

    assert response.status_code == 409
    assert client.get(f"/api/students/{second['id']}").json()["name"] == "Segunda"
    with engine.connect() as connection:
        assert connection.execute(select(audit_events.c.id)).first() is None


def test_group_correction_preserves_identity_memberships_and_audits(client, engine):
    student = create_student(
        engine, {"name": "Asignada", "phone": "612345678", "groupIds": []}
    )
    group = create_group(engine, _group_payload(studentIds=[student["id"]]))
    payload = {
        "name": "Grupo corregido",
        "level": group["level"],
        "modality": group["modality"],
        "weeklySchedule": group["weeklySchedule"],
        "recurrence": group["recurrence"],
        "endDate": group["endDate"],
        "oneOffDate": group["oneOffDate"],
        "classType": group["classType"],
        "capacity": group["capacity"],
        "studentIds": [student["id"]],
        "reason": "Corrección del nombre de grupo",
    }

    response = client.put(f"/api/admin/groups/{group['id']}", json=payload)

    assert response.status_code == 200
    assert response.json()["id"] == group["id"]
    assert response.json()["name"] == "Grupo corregido"
    with engine.connect() as connection:
        membership = connection.execute(select(group_students)).mappings().one()
        audit = connection.execute(select(audit_events)).mappings().one()
    assert membership["group_id"] == group["id"]
    assert membership["student_id"] == student["id"]
    assert audit["action"] == "group_corrected"
    assert audit["reason"] == "Corrección del nombre de grupo"


def test_student_deactivation_commits_account_and_history_before_auth_ban(
    client, engine, fixed_clock, monkeypatch
):
    student = create_student(
        engine, {"name": "Alumno con historial", "phone": "612345678", "groupIds": []}
    )
    auth_id = "00000000-0000-4000-8000-000000000093"
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id="00000000-0000-4000-8000-000000000094",
                auth_user_id=auth_id,
                student_id=student["id"],
                email="historial@example.test",
                role="student",
                active=True,
                must_change_password=False,
                created_at=fixed_clock,
            )
        )
    banned = []
    monkeypatch.setattr(accounts, "ban_auth_user", banned.append)

    missing_reason = client.delete(f"/api/students/{student['id']}")
    assert missing_reason.status_code == 422

    response = client.request(
        "DELETE",
        f"/api/students/{student['id']}",
        json={"reason": "Baja solicitada por el centro"},
    )

    assert response.status_code == 204
    assert banned == [auth_id]
    with engine.connect() as connection:
        active = connection.execute(
            select(application_accounts.c.active).where(
                application_accounts.c.student_id == student["id"]
            )
        ).scalar_one()
        audit = connection.execute(select(audit_events)).mappings().one()
    assert active is False
    assert audit["action"] == "student_deactivated"
    assert audit["reason"] == "Baja solicitada por el centro"
    assert '"active": true' in audit["before_json"]
    assert '"active": false' in audit["after_json"]
