from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import insert, select, update

from backend.app.db_context import Actor
from backend.app.seed import _add_session, seed_data
from backend.app.services import bookings, corrections
from backend.app.services.common import DomainError, subtract_elapsed
from backend.app.services.recovery_policy import update_policy
from backend.app.tables import (
    absences,
    audit_events,
    recoveries,
    recovery_entitlements,
    session_students,
    sessions,
    students,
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


@pytest.mark.parametrize(
    ("origin_start", "blocked_times", "allowed_time"),
    [
        (datetime(2026, 3, 29, 1, 30), [(4, 29), (4, 30)], (4, 31)),
        (datetime(2026, 10, 25, 1, 30), [(2, 30), (2, 45)], (3, 1)),
    ],
)
def test_recovery_correction_respects_elapsed_origin_end_across_dst(
    client, engine, monkeypatch, origin_start, blocked_times, allowed_time
):
    clock = subtract_elapsed(origin_start, timedelta(hours=23))
    seed_data(engine, clock)
    origin_session_id = _next_student_class(engine, 1, clock)
    with engine.begin() as connection:
        origin = connection.execute(
            select(sessions.c.group_id, sessions.c.capacity).where(
                sessions.c.id == origin_session_id
            )
        ).one()
        connection.execute(
            update(sessions)
            .where(sessions.c.id == origin_session_id)
            .values(starts_at=origin_start, duration_minutes=120)
        )
        next_day = origin_start.date() + timedelta(days=1)
        current_target_id = _add_session(
            connection,
            origin.group_id,
            datetime.combine(next_day, time(18, 0)),
            origin.capacity,
            [],
        )
        blocked_ids = [
            _add_session(
                connection,
                origin.group_id,
                datetime.combine(origin_start.date(), time(hour=hour, minute=minute)),
                origin.capacity,
                [],
            )
            for hour, minute in blocked_times
        ]
        allowed_id = _add_session(
            connection,
            origin.group_id,
            datetime.combine(
                origin_start.date(), time(hour=allowed_time[0], minute=allowed_time[1])
            ),
            origin.capacity,
            [],
        )

    monkeypatch.setenv("PILATES_TEST_NOW", clock.isoformat())
    absence = bookings.register_absence(
        engine,
        1,
        origin_session_id,
        registered_at=subtract_elapsed(origin_start, timedelta(hours=24)),
    )
    booking = bookings.book_recovery(engine, absence["id"], current_target_id)

    for destination_id in blocked_ids:
        with pytest.raises(DomainError, match="no cumple el plazo"):
            corrections.move_recovery(
                engine,
                booking["id"],
                destination_id,
                ADMIN,
                "El destino coincide con el fin de la clase original",
            )

    moved = corrections.move_recovery(
        engine,
        booking["id"],
        allowed_id,
        ADMIN,
        "El destino comienza después del fin de la clase original",
    )
    assert moved["sessionId"] == allowed_id


def test_correction_endpoints_are_administrator_only(student_client):
    response = student_client.post(
        "/api/corrections/absences/1/revoke", json={"reason": "Intento"}
    )
    assert response.status_code == 403


def test_concurrent_bookings_cannot_consume_the_same_entitlement_twice(
    engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    absence = bookings.register_absence(engine, 1, origin_session_id)
    options = bookings.eligible_recoveries(engine, absence["id"])
    assert len(options) >= 2

    def reserve(session_id):
        try:
            bookings.book_recovery(engine, absence["id"], session_id)
            return "booked"
        except DomainError:
            return "unavailable"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(reserve, [item["id"] for item in options[:2]]))

    assert outcomes.count("booked") == 1
    with engine.connect() as connection:
        saved = connection.execute(
            select(recoveries.c.id, recoveries.c.entitlement_id).where(
                recoveries.c.absence_id == absence["id"]
            )
        ).all()
        entitlement_status = connection.execute(
            select(recovery_entitlements.c.status).where(
                recovery_entitlements.c.id == absence["entitlementId"]
            )
        ).scalar_one()
    assert len(saved) == 1
    assert saved[0].entitlement_id == absence["entitlementId"]
    assert entitlement_status == "consumed"


def test_inactive_student_cannot_book_an_existing_recovery_right(engine, fixed_clock):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    absence = bookings.register_absence(engine, 1, origin_session_id)
    with engine.begin() as connection:
        connection.execute(
            update(students).where(students.c.id == 1).values(active=False)
        )

    with pytest.raises(DomainError, match="alumno inactivo"):
        bookings.eligible_recoveries(engine, absence["id"])
    with pytest.raises(DomainError, match="alumno inactivo"):
        bookings.book_recovery(engine, absence["id"], 1)

    with engine.connect() as connection:
        assert (
            connection.execute(
                select(recoveries.c.id).where(recoveries.c.absence_id == absence["id"])
            ).first()
            is None
        )
        assert (
            connection.execute(
                select(recovery_entitlements.c.status).where(
                    recovery_entitlements.c.id == absence["entitlementId"]
                )
            ).scalar_one()
            == "available"
        )


def test_expired_unreserved_absence_can_be_revoked_and_restores_its_seat(
    client, engine, fixed_clock, monkeypatch
):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    before_occupancy = bookings.occupancy_for_connection
    with engine.connect() as connection:
        origin_capacity = connection.execute(
            select(sessions.c.capacity).where(sessions.c.id == origin_session_id)
        ).scalar_one()
        origin_occupancy = before_occupancy(
            connection, origin_session_id, origin_capacity
        )[0]
    absence = bookings.register_absence(engine, 1, origin_session_id)
    with engine.connect() as connection:
        expiry = connection.execute(
            select(recovery_entitlements.c.expires_on).where(
                recovery_entitlements.c.id == absence["entitlementId"]
            )
        ).scalar_one()
    monkeypatch.setenv(
        "PILATES_TEST_NOW",
        datetime.combine(expiry + timedelta(days=1), datetime.min.time()).isoformat(),
    )
    bookings.expire_recovery_entitlements(engine)

    result = corrections.revoke_absence(
        engine, absence["id"], ADMIN, "Revocación tras caducar el derecho"
    )

    assert result["entitlementStatus"] == "revoked"
    with engine.connect() as connection:
        status = connection.execute(
            select(recovery_entitlements.c.status).where(
                recovery_entitlements.c.id == absence["entitlementId"]
            )
        ).scalar_one()
        saved_occupancy, capacity = bookings.occupancy_for_connection(
            connection, origin_session_id, origin_capacity
        )
    assert status == "revoked"
    assert saved_occupancy == origin_occupancy
    assert capacity == origin_capacity


def test_absence_revocation_rejects_restoring_a_seat_above_capacity(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    absence = bookings.register_absence(engine, 1, origin_session_id)
    with engine.connect() as connection:
        occupied, _ = bookings.occupancy_for_connection(
            connection,
            origin_session_id,
            connection.execute(
                select(sessions.c.capacity).where(sessions.c.id == origin_session_id)
            ).scalar_one(),
        )
    with engine.begin() as connection:
        connection.execute(
            update(sessions)
            .where(sessions.c.id == origin_session_id)
            .values(capacity=occupied)
        )

    with pytest.raises(DomainError, match="superaría el aforo"):
        corrections.revoke_absence(
            engine, absence["id"], ADMIN, "No cabe reponer la plaza"
        )

    with engine.connect() as connection:
        assert (
            connection.execute(
                select(absences.c.status).where(absences.c.id == absence["id"])
            ).scalar_one()
            == "accepted"
        )
        assert (
            connection.execute(
                select(recovery_entitlements.c.status).where(
                    recovery_entitlements.c.id == absence["entitlementId"]
                )
            ).scalar_one()
            == "available"
        )
        assert connection.execute(select(audit_events.c.id)).all() == []


def test_replacement_absence_at_start_rolls_back_old_absence_and_audit(
    client, engine, fixed_clock, monkeypatch
):
    seed_data(engine, fixed_clock)
    origin_session_id = _next_student_class(engine, 1, fixed_clock)
    original = bookings.register_absence(engine, 1, origin_session_id)
    replacement_session_id = _next_student_class(engine, 1, fixed_clock)
    with engine.connect() as connection:
        replacement_start = connection.execute(
            select(sessions.c.starts_at).where(sessions.c.id == replacement_session_id)
        ).scalar_one()
    update_policy(
        engine,
        {"noticeHours": 0, "recoveryDays": 7},
        ADMIN,
        "Sin preaviso para probar el límite exacto",
    )
    with engine.connect() as connection:
        audit_count = len(connection.execute(select(audit_events.c.id)).all())
    monkeypatch.setenv("PILATES_TEST_NOW", replacement_start.isoformat())

    with pytest.raises(DomainError, match="preaviso"):
        corrections.revoke_absence(
            engine,
            original["id"],
            ADMIN,
            "Sustituir por una clase que ya empieza",
            replacement_session_id,
        )

    with engine.connect() as connection:
        assert (
            connection.execute(
                select(absences.c.status).where(absences.c.id == original["id"])
            ).scalar_one()
            == "accepted"
        )
        assert (
            connection.execute(
                select(recovery_entitlements.c.status).where(
                    recovery_entitlements.c.id == original["entitlementId"]
                )
            ).scalar_one()
            == "available"
        )
        assert (
            connection.execute(
                select(absences.c.id).where(
                    absences.c.session_id == replacement_session_id,
                    absences.c.student_id == 1,
                )
            ).first()
            is None
        )
        assert len(connection.execute(select(audit_events.c.id)).all()) == audit_count
