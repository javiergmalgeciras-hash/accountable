from datetime import datetime

import pytest
from sqlalchemy import insert, select

from backend.app.db_context import Actor
from backend.app.seed import seed_data
from backend.app.services import bookings, corrections
from backend.app.services.common import DomainError
from backend.app.tables import (
    absences,
    audit_events,
    recoveries,
    recovery_entitlements,
    session_students,
    sessions,
)

ADMIN = Actor(
    account_id="00000000-0000-4000-8000-000000000001",
    auth_user_id="00000000-0000-4000-8000-000000000002",
    role="administrator",
    student_id=None,
    email="admin@example.test",
    active=True,
    must_change_password=False,
)
STUDENT = Actor(
    account_id="00000000-0000-4000-8000-000000000003",
    auth_user_id="00000000-0000-4000-8000-000000000004",
    role="student",
    student_id=1,
    email="student@example.test",
    active=True,
    must_change_password=False,
)


def _next_student_class(engine, student_id: int, fixed_clock: datetime) -> int:
    with engine.connect() as connection:
        return connection.execute(
            select(session_students.c.session_id)
            .join(sessions, sessions.c.id == session_students.c.session_id)
            .where(
                session_students.c.student_id == student_id,
                sessions.c.starts_at > fixed_clock,
                ~select(absences.c.id)
                .where(
                    absences.c.student_id == student_id,
                    absences.c.session_id == sessions.c.id,
                )
                .exists(),
            )
            .order_by(sessions.c.starts_at)
            .limit(1)
        ).scalar_one()


def test_absence_correction_revokes_available_right_and_audits_atomically(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    session_id = _next_student_class(engine, 1, fixed_clock)
    created = bookings.register_absence(engine, 1, session_id)

    result = corrections.revoke_absence(
        engine, created["id"], ADMIN, "Corrección solicitada por el centro"
    )

    assert result["status"] == "revoked"
    with engine.connect() as connection:
        absence = connection.execute(
            select(absences.c.status).where(absences.c.id == created["id"])
        ).scalar_one()
        entitlement = connection.execute(
            select(recovery_entitlements.c.status).where(
                recovery_entitlements.c.id == created["entitlementId"]
            )
        ).scalar_one()
        audit = connection.execute(select(audit_events)).mappings().one()
    assert absence == entitlement == "revoked"
    assert audit["actor_account_id"] == ADMIN.account_id
    assert audit["reason"] == "Corrección solicitada por el centro"
    assert '"status": "accepted"' in audit["before_json"]
    assert '"status": "revoked"' in audit["after_json"]


def test_absence_replacement_uses_current_policy_and_rolls_back_if_ineligible(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    old_session_id = _next_student_class(engine, 1, fixed_clock)
    with engine.begin() as connection:
        replacement_session_id = connection.execute(
            select(sessions.c.id)
            .where(
                sessions.c.starts_at > fixed_clock,
                sessions.c.id != old_session_id,
                sessions.c.class_type == "group",
            )
            .order_by(sessions.c.starts_at.desc())
            .limit(1)
        ).scalar_one()
        connection.execute(
            insert(session_students).values(
                session_id=replacement_session_id, student_id=1
            )
        )
    original = bookings.register_absence(engine, 1, old_session_id)

    corrected = corrections.revoke_absence(
        engine,
        original["id"],
        ADMIN,
        "La clase correcta se registró en el horario alternativo",
        replacement_session_id,
    )

    assert corrected["replacement"]["sessionId"] == replacement_session_id
    assert corrected["replacement"]["deadline"]
    with engine.connect() as connection:
        new_absence = (
            connection.execute(
                select(absences).where(absences.c.id == corrected["replacement"]["id"])
            )
            .mappings()
            .one()
        )
        new_entitlement = (
            connection.execute(
                select(recovery_entitlements).where(
                    recovery_entitlements.c.id
                    == corrected["replacement"]["entitlementId"]
                )
            )
            .mappings()
            .one()
        )
    assert new_absence.status == "accepted"
    assert new_entitlement.status == "available"

    second_origin = _next_student_class(engine, 2, fixed_clock)
    second = bookings.register_absence(engine, 2, second_origin)
    with pytest.raises(DomainError):
        corrections.revoke_absence(
            engine,
            second["id"],
            ADMIN,
            "No se permite backdating",
            replacement_session_id,
        )
    with engine.connect() as connection:
        still_accepted = connection.execute(
            select(absences.c.status).where(absences.c.id == second["id"])
        ).scalar_one()
        audit_count = connection.execute(select(audit_events.c.id)).all()
    assert still_accepted == "accepted"
    assert len(audit_count) == 1


def test_absence_with_consumed_or_booked_right_and_student_actor_cannot_be_revoked(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    absence = bookings.register_absence(engine, 1, origin_session_id)
    options = bookings.eligible_recoveries(engine, absence["id"])
    bookings.book_recovery(engine, absence["id"], options[0]["id"])

    with pytest.raises(DomainError):
        corrections.revoke_absence(engine, absence["id"], ADMIN, "No se debe alterar")
    with pytest.raises(DomainError):
        corrections.revoke_absence(
            engine, absence["id"], STUDENT, "Alumno no autorizado"
        )

    with engine.connect() as connection:
        assert (
            connection.execute(
                select(absences.c.status).where(absences.c.id == absence["id"])
            ).scalar_one()
            == "accepted"
        )
        assert connection.execute(select(audit_events.c.id)).all() == []


def test_recovery_move_preserves_booking_and_consumed_entitlement(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    absence = bookings.register_absence(engine, 1, origin_session_id)
    options = bookings.eligible_recoveries(engine, absence["id"])
    assert len(options) >= 2
    booking = bookings.book_recovery(engine, absence["id"], options[0]["id"])

    moved = corrections.move_recovery(
        engine,
        booking["id"],
        options[1]["id"],
        ADMIN,
        "Cambio autorizado por el centro",
    )

    assert moved["recoveryId"] == booking["id"]
    assert moved["sessionId"] == options[1]["id"]
    assert moved["status"] == "confirmed"
    assert moved["entitlementStatus"] == "consumed"
    with engine.connect() as connection:
        saved = (
            connection.execute(
                select(recoveries).where(recoveries.c.id == booking["id"])
            )
            .mappings()
            .one()
        )
        entitlement_status = connection.execute(
            select(recovery_entitlements.c.status).where(
                recovery_entitlements.c.id == booking["entitlementId"]
            )
        ).scalar_one()
        audit = connection.execute(select(audit_events)).mappings().one()
    assert saved.session_id == options[1]["id"]
    assert saved.status == "confirmed"
    assert entitlement_status == "consumed"
    assert audit["action"] == "recovery_moved"


def test_correction_endpoints_are_administrator_only(student_client):
    response = student_client.post(
        "/api/corrections/absences/1/revoke", json={"reason": "Intento"}
    )
    assert response.status_code == 403
