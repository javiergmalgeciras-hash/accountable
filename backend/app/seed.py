import argparse
from datetime import datetime, time, timedelta
from typing import TypedDict

from sqlalchemy import delete, insert, select

from backend.app.database import database_url, make_engine, upgrade_database
from backend.app.phones import normalize_phone
from backend.app.services.common import now_local
from backend.app.services.groups import _make_recurrence
from backend.app.synthetic_auth import require_development_sqlite
from backend.app.tables import (
    absences,
    application_accounts,
    audit_events,
    calendar_days,
    group_students,
    group_weekly_schedules,
    groups,
    recoveries,
    recovery_entitlements,
    session_students,
    sessions,
    students,
)


class SeedGroup(TypedDict):
    name: str
    level: str
    modality: str
    capacity: int
    count: int
    time: str
    duration: int


SEED_STUDENTS = 60
GROUPS: list[SeedGroup] = [
    {
        "name": "Reformer mañana",
        "level": "Inicial",
        "modality": "Reformer",
        "capacity": 8,
        "count": 6,
        "time": "08:00",
        "duration": 60,
    },
    {
        "name": "Suelo intermedio",
        "level": "Intermedio",
        "modality": "Suelo",
        "capacity": 10,
        "count": 10,
        "time": "09:30",
        "duration": 60,
    },
    {
        "name": "Reformer avanzado",
        "level": "Avanzado",
        "modality": "Reformer",
        "capacity": 8,
        "count": 5,
        "time": "11:00",
        "duration": 60,
    },
    {
        "name": "Suelo inicial",
        "level": "Inicial",
        "modality": "Suelo",
        "capacity": 10,
        "count": 4,
        "time": "16:30",
        "duration": 60,
    },
    {
        "name": "Reformer intermedio",
        "level": "Intermedio",
        "modality": "Reformer",
        "capacity": 8,
        "count": 8,
        "time": "18:00",
        "duration": 60,
    },
    {
        "name": "Suelo noche",
        "level": "Intermedio",
        "modality": "Suelo",
        "capacity": 10,
        "count": 8,
        "time": "19:30",
        "duration": 60,
    },
    {
        "name": "Reformer inicial tarde",
        "level": "Inicial",
        "modality": "Reformer",
        "capacity": 8,
        "count": 5,
        "time": "20:00",
        "duration": 60,
    },
    {
        "name": "Reformer avanzado tarde",
        "level": "Avanzado",
        "modality": "Reformer",
        "capacity": 8,
        "count": 8,
        "time": "20:30",
        "duration": 60,
    },
]


def _require_local_sqlite_engine(engine) -> None:
    require_development_sqlite(str(engine.url))


def clear_data(engine) -> None:
    _require_local_sqlite_engine(engine)
    with engine.begin() as conn:
        _clear(conn, clear_accounts=True)


def _clear(conn, *, clear_accounts: bool = False) -> None:
    if clear_accounts:
        conn.execute(delete(audit_events))
        conn.execute(delete(application_accounts))
    for table in (
        recoveries,
        recovery_entitlements,
        absences,
        session_students,
        sessions,
        group_students,
        group_weekly_schedules,
        calendar_days,
        groups,
        students,
    ):
        conn.execute(delete(table))


def empty_data(engine) -> None:
    clear_data(engine)


def seed_data(
    engine,
    now: datetime | None = None,
    *,
    clear_accounts: bool = False,
    seed_accounts: bool = False,
) -> None:
    current = (now or now_local()).replace(tzinfo=None, microsecond=0)
    today = current.date()
    with engine.begin() as conn:
        _clear(conn, clear_accounts=clear_accounts)
        student_ids = []
        for index in range(SEED_STUDENTS):
            result = conn.execute(
                insert(students).values(
                    name=f"Alumna de prueba {index + 1:02d}",
                    normalized_name=f"alumna de prueba {index + 1:02d}",
                    phone=normalize_phone(f"600000{index + 1:03d}"),
                    active=True,
                    created_at=current,
                )
            )
            student_ids.append(result.inserted_primary_key[0])
        group_ids = []
        assigned: dict[int, list[int]] = {}
        cursor = 0
        for index, definition in enumerate(GROUPS):
            result = conn.execute(
                insert(groups).values(
                    name=definition["name"],
                    level=definition["level"],
                    modality=definition["modality"],
                    weekday=today.weekday(),
                    start_time=definition["time"],
                    recurrence="Semanal",
                    capacity=definition["capacity"],
                    active=True,
                )
            )
            group_id = result.inserted_primary_key[0]
            group_ids.append(group_id)
            conn.execute(
                insert(group_weekly_schedules).values(
                    group_id=group_id,
                    weekday=today.weekday(),
                    start_time=definition["time"],
                    duration_minutes=definition["duration"],
                )
            )
            members = student_ids[cursor : cursor + definition["count"]]
            cursor += definition["count"]
            assigned[group_id] = members
            for student_id in members:
                conn.execute(
                    insert(group_students).values(
                        group_id=group_id, student_id=student_id
                    )
                )
            _make_recurrence(
                conn,
                group_id,
                {
                    "weekday": today.weekday(),
                    "start_time": definition["time"],
                    "duration_minutes": definition["duration"],
                    "capacity": definition["capacity"],
                    "class_type": "group",
                    "end_date": None,
                    "one_off_date": None,
                },
                today,
                days=42,
                include_past_today=True,
            )

        # A recovery booked on the seventh natural day after the original class.
        historical_start = datetime.combine(today - timedelta(days=7), time(9, 0))
        historical_origin = _add_session(
            conn,
            group_ids[7],
            historical_start,
            GROUPS[7]["capacity"],
            assigned[group_ids[7]],
            duration_minutes=GROUPS[7]["duration"],
        )
        historical_absence = conn.execute(
            insert(absences).values(
                student_id=assigned[group_ids[7]][0],
                session_id=historical_origin,
                registered_at=historical_start - timedelta(hours=24),
            )
        ).inserted_primary_key[0]
        historical_entitlement = conn.execute(
            insert(recovery_entitlements).values(
                absence_id=historical_absence,
                notice_hours=24,
                recovery_days=7,
                expires_on=today,
                status="consumed",
                created_at=historical_start - timedelta(hours=24),
            )
        ).inserted_primary_key[0]

        # The six day-of sessions show available and full classes, plus one recovery.
        for group_id, definition in zip(group_ids[:6], GROUPS[:6], strict=True):
            start = datetime.combine(today, time.fromisoformat(definition["time"]))
            session_id = conn.execute(
                select(sessions.c.id).where(
                    sessions.c.group_id == group_id, sessions.c.starts_at == start
                )
            ).scalar_one_or_none()
            if session_id is None:
                session_id = _add_session(
                    conn,
                    group_id,
                    start,
                    definition["capacity"],
                    assigned[group_id],
                    duration_minutes=definition["duration"],
                )
            if group_id == group_ids[2]:
                conn.execute(
                    insert(recoveries).values(
                        absence_id=historical_absence,
                        entitlement_id=historical_entitlement,
                        session_id=session_id,
                        confirmed_at=current,
                        status="confirmed",
                    )
                )

        # A class inside the 24-hour window demonstrates why an absence may be rejected.
        near_start = current + timedelta(hours=12)
        near_start = near_start.replace(
            minute=0 if near_start.minute < 30 else 30, second=0, microsecond=0
        )
        if near_start <= current + timedelta(hours=12):
            near_start += timedelta(minutes=30)
        near_session = _add_session(
            conn,
            group_ids[1],
            near_start,
            GROUPS[1]["capacity"],
            assigned[group_ids[1]],
            duration_minutes=GROUPS[1]["duration"],
        )
        conn.execute(
            insert(absences).values(
                student_id=assigned[group_ids[1]][0],
                session_id=near_session,
                registered_at=current,
                status="rejected",
            )
        )

        # An absence is already registered for a class two days ahead; its recovery is bookable
        # through the inclusive seventh day and one session beyond that is excluded.
        origin_start = datetime.combine(today + timedelta(days=2), time(8, 30))
        origin_id = _add_session(
            conn,
            group_ids[0],
            origin_start,
            GROUPS[0]["capacity"],
            assigned[group_ids[0]],
            duration_minutes=GROUPS[0]["duration"],
        )
        origin_absence_id = conn.execute(
            insert(absences).values(
                student_id=assigned[group_ids[0]][0],
                session_id=origin_id,
                registered_at=current,
            )
        ).inserted_primary_key[0]
        conn.execute(
            insert(recovery_entitlements).values(
                absence_id=origin_absence_id,
                notice_hours=24,
                recovery_days=7,
                expires_on=origin_start.date() + timedelta(days=7),
                status="available",
                created_at=current,
            )
        )
        inclusive_day = today + timedelta(days=9)
        excluded_day = today + timedelta(days=10)
        _add_session(
            conn,
            group_ids[6],
            datetime.combine(inclusive_day, time(16, 0)),
            GROUPS[6]["capacity"],
            assigned[group_ids[6]],
            duration_minutes=GROUPS[6]["duration"],
        )
        _add_session(
            conn,
            group_ids[6],
            datetime.combine(excluded_day, time(17, 0)),
            GROUPS[6]["capacity"],
            assigned[group_ids[6]],
            duration_minutes=GROUPS[6]["duration"],
        )

        holiday = today + timedelta(days=12)
        conn.execute(
            insert(calendar_days).values(
                day=holiday, is_non_working=True, note="Festivo de ejemplo"
            )
        )
        manual_group = group_ids[3]
        _add_session(
            conn,
            manual_group,
            datetime.combine(holiday, time(10, 0)),
            GROUPS[3]["capacity"],
            assigned[manual_group],
            manual=True,
            duration_minutes=GROUPS[3]["duration"],
        )
        if seed_accounts:
            _insert_local_accounts(conn, current)


def _insert_local_accounts(connection, current: datetime) -> None:
    student_ids = (
        connection.execute(select(students.c.id).order_by(students.c.id).limit(2))
        .scalars()
        .all()
    )
    if len(student_ids) != 2:
        raise RuntimeError("La semilla local necesita al menos dos alumnos.")
    records = (
        (
            "00000000-0000-4000-8000-000000000201",
            "00000000-0000-4000-8000-000000000101",
            None,
            "admin@example.test",
            "administrator",
            False,
        ),
        (
            "00000000-0000-4000-8000-000000000202",
            "00000000-0000-4000-8000-000000000102",
            student_ids[0],
            "student@example.test",
            "student",
            False,
        ),
        (
            "00000000-0000-4000-8000-000000000203",
            "00000000-0000-4000-8000-000000000103",
            student_ids[1],
            "pending@example.test",
            "student",
            True,
        ),
        (
            "00000000-0000-4000-8000-000000000204",
            "00000000-0000-4000-8000-000000000104",
            None,
            "pending-admin@example.test",
            "administrator",
            True,
        ),
    )
    connection.execute(
        insert(application_accounts),
        [
            {
                "id": account_id,
                "auth_user_id": auth_user_id,
                "student_id": student_id,
                "email": email,
                "role": role,
                "active": True,
                "must_change_password": must_change_password,
                "created_at": current,
            }
            for (
                account_id,
                auth_user_id,
                student_id,
                email,
                role,
                must_change_password,
            ) in records
        ],
    )


def seed_local_accounts(engine, now: datetime | None = None) -> None:
    current = (now or now_local()).replace(tzinfo=None, microsecond=0)
    with engine.begin() as connection:
        _insert_local_accounts(connection, current)


def _add_session(
    conn,
    group_id: int,
    start: datetime,
    capacity: int,
    members: list[int],
    manual: bool = False,
    duration_minutes: int | None = None,
) -> int:
    existing = conn.execute(
        select(sessions.c.id).where(
            sessions.c.group_id == group_id, sessions.c.starts_at == start
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    group = conn.execute(
        select(groups.c.level, groups.c.modality).where(groups.c.id == group_id)
    ).one()
    result = conn.execute(
        insert(sessions).values(
            group_id=group_id,
            starts_at=start,
            duration_minutes=duration_minutes,
            level=group.level,
            modality=group.modality,
            capacity=capacity,
            enabled=True,
            manual=manual,
        )
    )
    session_id = result.inserted_primary_key[0]
    for student_id in members:
        conn.execute(
            insert(session_students).values(
                session_id=session_id, student_id=student_id
            )
        )
    return session_id


def confirmed(action: str, input_fn=input) -> bool:
    reply = (
        input_fn(f"{action} datos de desarrollo. Escribe yes para confirmar: ")
        .strip()
        .casefold()
    )
    if reply != "yes":
        print("Operación cancelada; no se cambiaron datos.")
        return False
    return True


def run_operation(
    engine, *, empty: bool = False, yes: bool = False, input_fn=input
) -> bool:
    _require_local_sqlite_engine(engine)
    action = (
        "Vaciar" if empty else "Reponer la semilla ficticia y vaciar los datos actuales"
    )
    if not yes and not confirmed(action, input_fn):
        return False
    if empty:
        empty_data(engine)
        print("Datos locales vaciados.")
    else:
        seed_data(engine, clear_accounts=True, seed_accounts=True)
        print("Datos ficticios cargados.")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gestiona los datos locales ficticios de Belén Pilates."
    )
    parser.add_argument(
        "--empty",
        action="store_true",
        help="Vacía los datos locales en lugar de reponer la semilla.",
    )
    parser.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    url = database_url()
    try:
        require_development_sqlite(url)
    except RuntimeError as exc:
        parser.error(str(exc))
    upgrade_database(url)
    engine = make_engine(url)
    try:
        run_operation(engine, empty=args.empty, yes=args.yes)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
