from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import insert, select, update

from backend.app.db_context import Actor
from backend.app.seed import _add_session, seed_data
from backend.app.services import bookings
from backend.app.services.bookings import register_absence
from backend.app.services.common import (
    DomainError,
    add_elapsed,
    subtract_elapsed,
)
from backend.app.services.corrections import revoke_absence
from backend.app.services.recovery_policy import get_policy, update_policy
from backend.app.tables import (
    absences,
    application_accounts,
    groups,
    recovery_entitlements,
    session_students,
    sessions,
)

ADMIN_ID = "00000000-0000-4000-8000-000000000041"


@pytest.fixture
def administrator(engine):
    actor = Actor(
        account_id=ADMIN_ID,
        auth_user_id="00000000-0000-4000-8000-000000000042",
        role="administrator",
        student_id=None,
        email="policy-admin@example.test",
        active=True,
        must_change_password=False,
    )
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id=actor.account_id,
                auth_user_id=actor.auth_user_id,
                student_id=None,
                email=actor.email,
                role=actor.role,
                active=True,
                must_change_password=False,
                created_at=datetime(2026, 11, 17, 12, 0),
            )
        )
    return actor


def _future_unmarked_assignments(engine, fixed_clock):
    with engine.connect() as connection:
        return connection.execute(
            select(
                sessions.c.id.label("session_id"),
                sessions.c.starts_at,
                sessions.c.group_id,
                sessions.c.capacity,
                sessions.c.duration_minutes,
                session_students.c.student_id,
            )
            .join(session_students, session_students.c.session_id == sessions.c.id)
            .where(
                sessions.c.class_type == "group",
                sessions.c.starts_at >= fixed_clock + timedelta(days=2),
                ~select(absences.c.id)
                .where(
                    absences.c.session_id == sessions.c.id,
                    absences.c.student_id == session_students.c.student_id,
                    absences.c.status == "accepted",
                )
                .exists(),
            )
            .order_by(
                sessions.c.starts_at, sessions.c.id, session_students.c.student_id
            )
        ).all()


def _two_students_in_one_session(assignments):
    by_session = {}
    for row in assignments:
        by_session.setdefault(row.session_id, []).append(row)
    return next(rows[:2] for rows in by_session.values() if len(rows) >= 2)


def test_default_policy_and_changes_apply_only_to_later_absences(engine, administrator):
    seed_data(engine, datetime(2026, 11, 17, 12, 0))
    assert get_policy(engine) == {
        "noticeHours": 24,
        "recoveryDays": 7,
        "updatedAt": get_policy(engine)["updatedAt"],
    }
    with engine.connect() as connection:
        existing = connection.execute(
            select(
                recovery_entitlements.c.id,
                recovery_entitlements.c.notice_hours,
                recovery_entitlements.c.recovery_days,
                recovery_entitlements.c.expires_on,
            )
            .where(recovery_entitlements.c.status == "available")
            .limit(1)
        ).one()
        candidates = connection.execute(
            select(sessions.c.id, sessions.c.starts_at)
            .join(session_students, session_students.c.session_id == sessions.c.id)
            .outerjoin(
                absences,
                (absences.c.session_id == sessions.c.id)
                & (absences.c.student_id == session_students.c.student_id),
            )
            .where(
                sessions.c.starts_at > datetime(2026, 11, 28, 12, 0),
                absences.c.id.is_(None),
            )
            .limit(1)
        ).one()
        student_id = connection.execute(
            select(session_students.c.student_id)
            .where(session_students.c.session_id == candidates.id)
            .limit(1)
        ).scalar_one()

    update_policy(
        engine,
        {"noticeHours": 0, "recoveryDays": 10},
        administrator,
        "Ajuste aprobado para la prueba",
    )
    with engine.connect() as connection:
        old_after = (
            connection.execute(
                select(recovery_entitlements).where(
                    recovery_entitlements.c.id == existing.id
                )
            )
            .mappings()
            .one()
        )
    assert old_after.notice_hours == existing.notice_hours == 24
    assert old_after.recovery_days == existing.recovery_days == 7
    assert old_after.expires_on == existing.expires_on

    absence = register_absence(
        engine,
        student_id,
        candidates.id,
        registered_at=datetime(2026, 11, 17, 12, 0),
    )
    with engine.connect() as connection:
        new_entitlement = (
            connection.execute(
                select(recovery_entitlements).where(
                    recovery_entitlements.c.id == absence["entitlementId"]
                )
            )
            .mappings()
            .one()
        )
    assert new_entitlement.notice_hours == 0
    assert new_entitlement.recovery_days == 10
    assert new_entitlement.expires_on.isoformat() == absence["deadline"]


@pytest.mark.parametrize(
    ("notice_hours", "recovery_days"),
    [(-1, 7), (24.5, 7), (24, 0), (24, True)],
)
def test_policy_rejects_invalid_limits_without_change(
    engine, administrator, notice_hours, recovery_days
):
    with pytest.raises(DomainError):
        update_policy(
            engine,
            {"noticeHours": notice_hours, "recoveryDays": recovery_days},
            administrator,
            "Motivo de prueba",
        )
    assert get_policy(engine)["noticeHours"] == 24
    assert get_policy(engine)["recoveryDays"] == 7


@pytest.mark.parametrize(
    ("notice_hours", "recovery_days"),
    [(True, 7), (24, True)],
)
def test_policy_endpoint_rejects_boolean_hours_and_days(
    client, notice_hours, recovery_days
):
    response = client.put(
        "/api/recovery-policy",
        json={
            "noticeHours": notice_hours,
            "recoveryDays": recovery_days,
            "reason": "Prueba de tipo estricto",
        },
    )

    assert response.status_code == 422


def test_policy_requires_a_nonempty_audit_reason(engine, administrator):
    with pytest.raises(DomainError, match="motivo"):
        update_policy(
            engine,
            {"noticeHours": 12, "recoveryDays": 9},
            administrator,
            "  ",
        )
    assert get_policy(engine)["noticeHours"] == 24
    assert get_policy(engine)["recoveryDays"] == 7


def test_zero_notice_accepts_before_start_but_rejects_at_start(
    engine, administrator, fixed_clock
):
    seed_data(engine, fixed_clock)
    update_policy(
        engine,
        {"noticeHours": 0, "recoveryDays": 7},
        administrator,
        "Sin preaviso mínimo",
    )
    first, second = _two_students_in_one_session(
        _future_unmarked_assignments(engine, fixed_clock)
    )

    register_absence(
        engine,
        first.student_id,
        first.session_id,
        registered_at=first.starts_at - timedelta(minutes=1),
    )
    with pytest.raises(DomainError, match="al menos 0 horas"):
        register_absence(
            engine,
            second.student_id,
            second.session_id,
            registered_at=second.starts_at,
        )

    with engine.connect() as connection:
        assert (
            connection.execute(
                select(absences.c.id).where(
                    absences.c.session_id == second.session_id,
                    absences.c.student_id == second.student_id,
                )
            ).first()
            is None
        )
        assert (
            connection.execute(
                select(recovery_entitlements.c.id)
                .join(absences, absences.c.id == recovery_entitlements.c.absence_id)
                .where(
                    absences.c.session_id == second.session_id,
                    absences.c.student_id == second.student_id,
                )
            ).first()
            is None
        )


def test_repeated_absence_after_revocation_returns_conflict_and_keeps_history(
    client, engine, administrator, fixed_clock
):
    seed_data(engine, fixed_clock)
    assignment = _future_unmarked_assignments(engine, fixed_clock)[0]
    absence = register_absence(
        engine,
        assignment.student_id,
        assignment.session_id,
        registered_at=assignment.starts_at - timedelta(hours=24),
    )
    revoke_absence(engine, absence["id"], administrator, "Registro corregido")

    response = client.post(
        "/api/absences",
        json={"studentId": assignment.student_id, "sessionId": assignment.session_id},
    )

    assert response.status_code == 409
    assert "Ya hay una ausencia registrada" in response.json()["detail"]
    with engine.connect() as connection:
        absence_statuses = (
            connection.execute(
                select(absences.c.status).where(
                    absences.c.student_id == assignment.student_id,
                    absences.c.session_id == assignment.session_id,
                )
            )
            .scalars()
            .all()
        )
        entitlement_status = connection.execute(
            select(recovery_entitlements.c.status)
            .join(absences, absences.c.id == recovery_entitlements.c.absence_id)
            .where(absences.c.id == absence["id"])
        ).scalar_one()
    assert absence_statuses == ["revoked"]
    assert entitlement_status == "revoked"


def test_student_repeated_absence_after_revocation_conflicts_after_class_starts(
    student_client, engine, administrator, fixed_clock, monkeypatch
):
    seed_data(engine, fixed_clock)
    assignment = next(
        row
        for row in _future_unmarked_assignments(engine, fixed_clock)
        if row.student_id == 1
    )
    absence = register_absence(
        engine,
        assignment.student_id,
        assignment.session_id,
        registered_at=assignment.starts_at - timedelta(hours=24),
    )
    revoke_absence(engine, absence["id"], administrator, "Registro corregido")
    monkeypatch.setattr(
        bookings, "now_local", lambda: assignment.starts_at + timedelta(minutes=1)
    )

    response = student_client.post(
        "/api/portal/absences", json={"sessionId": assignment.session_id}
    )

    assert response.status_code == 409
    assert "Ya hay una ausencia registrada" in response.json()["detail"]


def test_absence_eligible_sessions_use_exact_notice_boundary(engine, fixed_clock):
    seed_data(engine, fixed_clock)
    assignment = _future_unmarked_assignments(engine, fixed_clock)[0]
    at_boundary = assignment.starts_at - timedelta(hours=24)

    allowed = bookings.eligible_absence_sessions(
        engine, assignment.student_id, as_of=at_boundary
    )
    too_late = bookings.eligible_absence_sessions(
        engine, assignment.student_id, as_of=at_boundary + timedelta(seconds=1)
    )

    assert assignment.session_id in {session["id"] for session in allowed}
    assert assignment.session_id not in {session["id"] for session in too_late}


def test_same_day_recovery_starts_after_origin_end_and_keeps_class_type(
    engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    assignment = _future_unmarked_assignments(engine, fixed_clock)[0]
    absence = register_absence(
        engine,
        assignment.student_id,
        assignment.session_id,
        registered_at=assignment.starts_at - timedelta(hours=24),
    )
    original_end = assignment.starts_at + timedelta(minutes=assignment.duration_minutes)
    with engine.begin() as connection:
        before_end = _add_session(
            connection,
            assignment.group_id,
            original_end - timedelta(minutes=1),
            assignment.capacity,
            [],
        )
        at_end = _add_session(
            connection,
            assignment.group_id,
            original_end,
            assignment.capacity,
            [],
        )
        after_end = _add_session(
            connection,
            assignment.group_id,
            original_end + timedelta(minutes=1),
            assignment.capacity,
            [],
        )
        individual_group_id = connection.execute(
            insert(groups)
            .values(
                name="Individual incompatible",
                level="Inicial",
                modality="Reformer",
                weekday=assignment.starts_at.weekday(),
                start_time="11:00",
                recurrence="Semanal",
                class_type="individual",
                capacity=1,
                active=True,
            )
            .returning(groups.c.id)
        ).scalar_one()
        individual_target = connection.execute(
            insert(sessions)
            .values(
                group_id=individual_group_id,
                starts_at=original_end + timedelta(hours=1),
                duration_minutes=60,
                level="Inicial",
                modality="Reformer",
                class_type="individual",
                capacity=1,
                enabled=True,
                manual=True,
            )
            .returning(sessions.c.id)
        ).scalar_one()

    options = bookings.eligible_recoveries(engine, absence["id"])
    option_ids = {option["id"] for option in options}

    assert before_end not in option_ids
    assert at_end not in option_ids
    assert after_end in option_ids
    assert individual_target not in option_ids


@pytest.mark.parametrize(
    ("clock", "starts_at"),
    [
        (datetime(2026, 3, 27, 1, 0), datetime(2026, 3, 29, 3, 30)),
        (datetime(2026, 10, 23, 1, 0), datetime(2026, 10, 25, 3, 30)),
    ],
)
def test_absence_notice_uses_elapsed_hours_across_dst(
    engine, monkeypatch, clock, starts_at
):
    seed_data(engine, clock)
    first, second = _two_students_in_one_session(
        _future_unmarked_assignments(engine, clock)
    )
    with engine.begin() as connection:
        connection.execute(
            update(sessions)
            .where(sessions.c.id == first.session_id)
            .values(starts_at=starts_at)
        )
    monkeypatch.setenv("PILATES_TEST_NOW", clock.isoformat())
    exact_cutoff = subtract_elapsed(starts_at, timedelta(hours=24))

    register_absence(
        engine,
        first.student_id,
        first.session_id,
        registered_at=exact_cutoff,
    )
    with pytest.raises(DomainError, match="al menos 24 horas"):
        register_absence(
            engine,
            second.student_id,
            second.session_id,
            registered_at=exact_cutoff + timedelta(minutes=30),
        )

    assert exact_cutoff.tzinfo is not None
    assert (
        len(
            [
                item
                for item in bookings.list_absences(engine)
                if item["studentId"] == first.student_id
                and item["sessionId"] == first.session_id
            ]
        )
        == 1
    )
    assert not any(
        item["studentId"] == second.student_id
        and item["sessionId"] == second.session_id
        for item in bookings.list_absences(engine)
    )


@pytest.mark.parametrize(
    ("clock", "origin_start", "blocked_times", "allowed_time", "expected_end"),
    [
        (
            datetime(2026, 3, 28, 0, 0),
            datetime(2026, 3, 29, 1, 30),
            [(4, 29), (4, 30)],
            (4, 31),
            "2026-03-29T04:30:00+02:00",
        ),
        (
            datetime(2026, 10, 24, 0, 0),
            datetime(2026, 10, 25, 1, 30),
            [(2, 30), (2, 45)],
            (3, 1),
            "2026-10-25T02:30:00+01:00",
        ),
    ],
)
def test_same_day_recovery_end_uses_elapsed_duration_across_dst(
    engine,
    monkeypatch,
    clock,
    origin_start,
    blocked_times,
    allowed_time,
    expected_end,
):
    seed_data(engine, clock)
    assignment = _future_unmarked_assignments(engine, clock)[0]
    with engine.begin() as connection:
        connection.execute(
            update(sessions)
            .where(sessions.c.id == assignment.session_id)
            .values(starts_at=origin_start, duration_minutes=120)
        )
    monkeypatch.setenv("PILATES_TEST_NOW", clock.isoformat())
    absence = register_absence(
        engine,
        assignment.student_id,
        assignment.session_id,
        registered_at=subtract_elapsed(origin_start, timedelta(hours=24)),
    )
    original_end = add_elapsed(origin_start, timedelta(minutes=120))
    assert original_end.isoformat() == expected_end

    with engine.begin() as connection:
        blocked_ids = [
            _add_session(
                connection,
                assignment.group_id,
                datetime.combine(origin_start.date(), time(hour=hour, minute=minute)),
                assignment.capacity,
                [],
                duration_minutes=60,
            )
            for hour, minute in blocked_times
        ]
        allowed_id = _add_session(
            connection,
            assignment.group_id,
            datetime.combine(
                origin_start.date(),
                time(hour=allowed_time[0], minute=allowed_time[1]),
            ),
            assignment.capacity,
            [],
            duration_minutes=60,
        )

    option_ids = {
        item["id"] for item in bookings.eligible_recoveries(engine, absence["id"])
    }
    assert all(target_id not in option_ids for target_id in blocked_ids)
    assert allowed_id in option_ids


def test_recovery_deadline_is_inclusive_and_expiration_preserves_consumed_rights(
    engine, fixed_clock, monkeypatch
):
    seed_data(engine, fixed_clock)
    first, second = _two_students_in_one_session(
        _future_unmarked_assignments(engine, fixed_clock)
    )
    first_absence = register_absence(
        engine,
        first.student_id,
        first.session_id,
        registered_at=first.starts_at - timedelta(hours=24),
    )
    second_absence = register_absence(
        engine,
        second.student_id,
        second.session_id,
        registered_at=second.starts_at - timedelta(hours=24),
    )
    deadline = first.starts_at.date() + timedelta(days=7)
    with engine.begin() as connection:
        target_id = _add_session(
            connection,
            first.group_id,
            datetime.combine(deadline, time(18, 0)),
            first.capacity,
            [],
        )

    bookings.book_recovery(engine, first_absence["id"], target_id)
    monkeypatch.setenv(
        "PILATES_TEST_NOW",
        datetime.combine(deadline, time(12, 0)).isoformat(),
    )
    options_on_deadline = bookings.eligible_recoveries(engine, second_absence["id"])
    assert target_id in {option["id"] for option in options_on_deadline}
    with engine.connect() as connection:
        assert (
            connection.execute(
                select(recovery_entitlements.c.status).where(
                    recovery_entitlements.c.id == second_absence["entitlementId"]
                )
            ).scalar_one()
            == "available"
        )

    monkeypatch.setenv(
        "PILATES_TEST_NOW",
        datetime.combine(deadline + timedelta(days=1), time.min).isoformat(),
    )
    bookings.expire_recovery_entitlements(engine)
    with engine.connect() as connection:
        statuses = dict(
            connection.execute(
                select(
                    recovery_entitlements.c.id, recovery_entitlements.c.status
                ).where(
                    recovery_entitlements.c.id.in_(
                        [
                            first_absence["entitlementId"],
                            second_absence["entitlementId"],
                        ]
                    )
                )
            ).all()
        )
    assert statuses[first_absence["entitlementId"]] == "consumed"
    assert statuses[second_absence["entitlementId"]] == "expired"
    assert get_policy(engine)["noticeHours"] == 24
