from datetime import datetime

import pytest
from sqlalchemy import insert, select

from backend.app.db_context import Actor
from backend.app.seed import seed_data
from backend.app.services.bookings import register_absence
from backend.app.services.common import DomainError
from backend.app.services.recovery_policy import get_policy, update_policy
from backend.app.tables import (
    absences,
    application_accounts,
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


def test_policy_requires_a_nonempty_audit_reason(engine, administrator):
    with pytest.raises(DomainError, match="motivo"):
        update_policy(
            engine,
            {"noticeHours": 12, "recoveryDays": 9},
            administrator,
            "  ",
        )
    assert get_policy(engine)["noticeHours"] == 24
