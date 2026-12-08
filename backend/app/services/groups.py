from datetime import date, datetime, timedelta
from typing import NotRequired, TypedDict

from sqlalchemy import delete, insert, select, update
from sqlalchemy.exc import IntegrityError

from backend.app.db_context import Actor
from backend.app.services.audit import write_event
from backend.app.services.common import (
    MUTATION_LOCK,
    DomainError,
    clean_required,
    normalize_name,
    now_local,
    parse_time,
)
from backend.app.services.sessions import occupancy, refresh_roster
from backend.app.tables import (
    absences,
    group_students,
    group_weekly_schedules,
    groups,
    recoveries,
    session_students,
    sessions,
    students,
)


class WeeklyScheduleEntry(TypedDict):
    weekday: int
    start_time: str
    duration_minutes: int | None


class RecurrenceValues(TypedDict):
    weekday: int
    start_time: str
    capacity: int
    class_type: str
    end_date: date | None
    one_off_date: date | None
    duration_minutes: NotRequired[int | None]
    weekly_schedule: NotRequired[list[WeeklyScheduleEntry]]


class ValidatedGroupValues(RecurrenceValues):
    name: str
    level: str
    modality: str
    recurrence: str


def _validated_schedule(
    payload: dict, legacy_duration_days: set[int] | None
) -> list[WeeklyScheduleEntry]:
    schedule_payload = payload.get("weeklySchedule")
    has_weekly_schedule = schedule_payload is not None
    if schedule_payload is None:
        schedule_payload = [
            {"weekday": payload.get("weekday"), "startTime": payload.get("startTime")}
        ]
    if not isinstance(schedule_payload, list) or not 1 <= len(schedule_payload) <= 7:
        raise DomainError("Selecciona al menos un día para el horario semanal.")
    schedule: list[WeeklyScheduleEntry] = []
    used_weekdays: set[int] = set()
    for item in schedule_payload:
        if not isinstance(item, dict):
            raise DomainError("El horario semanal no es válido.")
        weekday = item.get("weekday")
        if (
            not isinstance(weekday, int)
            or isinstance(weekday, bool)
            or not 0 <= weekday <= 6
        ):
            raise DomainError("El día de la semana no es válido.")
        if weekday in used_weekdays:
            raise DomainError("Solo puede haber un horario por día de la semana.")
        used_weekdays.add(weekday)
        start_time = item.get("startTime")
        if not isinstance(start_time, str):
            raise DomainError("El horario debe tener formato HH:MM.")
        starts = parse_time(start_time)
        duration = item.get("durationMinutes")
        if (
            duration is None
            and has_weekly_schedule
            and weekday not in (legacy_duration_days or set())
        ):
            raise DomainError("Indica la duración de cada día en minutos.")
        if duration is not None and (
            not isinstance(duration, int) or isinstance(duration, bool) or duration < 1
        ):
            raise DomainError(
                "La duración debe ser un número entero de minutos mayor que cero."
            )
        schedule.append(
            {
                "weekday": weekday,
                "start_time": starts.strftime("%H:%M"),
                "duration_minutes": duration,
            }
        )
    schedule.sort(key=lambda item: item["weekday"])
    return schedule


def _validated_capacity(payload: dict, student_count: int) -> tuple[int, str]:
    capacity = payload.get("capacity")
    if not isinstance(capacity, int) or not 1 <= capacity <= 50:
        raise DomainError("El aforo debe estar entre 1 y 50.")
    class_type = payload.get("classType") or (
        "individual" if capacity == 1 else "group"
    )
    if class_type not in {"individual", "group"}:
        raise DomainError("El tipo de clase no es válido.")
    if (class_type == "individual" and capacity != 1) or (
        class_type == "group" and capacity < 2
    ):
        raise DomainError(
            "Las clases individuales tienen aforo 1; los grupos, más de 1."
        )
    if student_count > capacity:
        raise DomainError(
            "El aforo no puede ser menor que el número de alumnos asignados."
        )
    return capacity, class_type


def _parse_optional_date(value, label: str) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise DomainError(f"La fecha {label} no es válida.") from exc
    raise DomainError(f"La fecha {label} no es válida.")


def _validate(
    payload: dict, student_count: int, *, legacy_duration_days: set[int] | None = None
) -> ValidatedGroupValues:
    name = clean_required(payload["name"], "El nombre del grupo")
    level = clean_required(payload["level"], "El nivel", 40)
    modality = clean_required(payload["modality"], "La modalidad", 40)
    schedule = _validated_schedule(payload, legacy_duration_days)
    first_schedule = schedule[0]
    capacity, class_type = _validated_capacity(payload, student_count)
    recurrence = payload.get("recurrence", "Semanal")
    if recurrence not in {"Semanal", "Puntual"}:
        raise DomainError("Selecciona una clase semanal o puntual.")

    end_date = _parse_optional_date(payload.get("endDate"), "final")
    one_off_date = _parse_optional_date(payload.get("oneOffDate"), "de la clase")
    if recurrence == "Puntual" and one_off_date is None:
        raise DomainError("Indica la fecha de la clase puntual.")
    if recurrence == "Puntual" and end_date is not None:
        raise DomainError("La fecha final solo corresponde a un grupo semanal.")
    if recurrence == "Puntual" and len(schedule) != 1:
        raise DomainError("Una clase puntual debe tener un único horario.")
    if recurrence == "Semanal" and one_off_date is not None:
        raise DomainError("La fecha puntual solo corresponde a una clase puntual.")
    return {
        "name": name,
        "level": level,
        "modality": modality,
        "weekday": first_schedule["weekday"],
        "start_time": first_schedule["start_time"],
        "recurrence": recurrence,
        "capacity": capacity,
        "class_type": class_type,
        "end_date": end_date,
        "one_off_date": one_off_date,
        "weekly_schedule": schedule,
    }


def _student_ids(conn, ids: list[int]) -> list[int]:
    chosen = list(dict.fromkeys(ids))
    found = (
        conn.execute(
            select(students.c.id).where(
                students.c.id.in_(chosen), students.c.active.is_(True)
            )
        )
        .scalars()
        .all()
        if chosen
        else []
    )
    if len(found) != len(chosen):
        raise DomainError("Uno o más alumnos no están disponibles.")
    return chosen


def _make_session(
    conn,
    group_id: int,
    starts_at: datetime,
    capacity: int,
    manual: bool = False,
    duration_minutes: int | None = None,
) -> int:
    group = conn.execute(
        select(groups.c.level, groups.c.modality, groups.c.class_type).where(
            groups.c.id == group_id
        )
    ).one()
    result = conn.execute(
        insert(sessions).values(
            group_id=group_id,
            starts_at=starts_at,
            duration_minutes=duration_minutes,
            level=group.level,
            modality=group.modality,
            class_type=group.class_type,
            capacity=capacity,
            enabled=True,
            manual=manual,
        )
    )
    session_id = result.inserted_primary_key[0]
    ids = (
        conn.execute(
            select(group_students.c.student_id).where(
                group_students.c.group_id == group_id
            )
        )
        .scalars()
        .all()
    )
    for student_id in ids:
        conn.execute(
            insert(session_students).values(
                session_id=session_id, student_id=student_id
            )
        )
    return session_id


def _make_recurrence(
    conn,
    group_id: int,
    values: RecurrenceValues,
    from_day: date,
    days: int = 42,
    include_past_today: bool = False,
) -> None:
    schedule: list[WeeklyScheduleEntry] | None = values.get("weekly_schedule")
    if not schedule:
        schedule = [
            {
                "weekday": values["weekday"],
                "start_time": values["start_time"],
                "duration_minutes": values.get("duration_minutes"),
            }
        ]
    schedule_by_day = {
        item["weekday"]: (parse_time(item["start_time"]), item["duration_minutes"])
        for item in schedule
    }
    if values.get("recurrence", "Semanal") == "Puntual":
        start_time, duration_minutes = next(iter(schedule_by_day.values()))
        one_off_day = values.get("one_off_date")
        if one_off_day is not None:
            starts_at = datetime.combine(one_off_day, start_time)
            if not conn.execute(
                select(sessions.c.id).where(
                    sessions.c.group_id == group_id,
                    sessions.c.starts_at == starts_at,
                )
            ).first():
                _make_session(
                    conn,
                    group_id,
                    starts_at,
                    values["capacity"],
                    duration_minutes=duration_minutes,
                )
        return
    for offset in range(days):
        day = from_day + timedelta(days=offset)
        end_date = values.get("end_date")
        if end_date is not None and day > end_date:
            continue
        occurrence = schedule_by_day.get(day.weekday())
        if occurrence is None:
            continue
        starts, duration_minutes = occurrence
        start = datetime.combine(day, starts)
        if not include_past_today and start <= now_local():
            continue
        exists = conn.execute(
            select(sessions.c.id).where(
                sessions.c.group_id == group_id, sessions.c.starts_at == start
            )
        ).first()
        if not exists:
            _make_session(
                conn,
                group_id,
                start,
                values["capacity"],
                duration_minutes=duration_minutes,
            )


def _store_weekly_schedule(
    conn, group_id: int, schedule: list[WeeklyScheduleEntry]
) -> None:
    conn.execute(
        delete(group_weekly_schedules).where(
            group_weekly_schedules.c.group_id == group_id
        )
    )
    conn.execute(
        insert(group_weekly_schedules),
        [{"group_id": group_id, **item} for item in schedule],
    )


def _detail(conn, group_id: int) -> dict:
    row = conn.execute(select(groups).where(groups.c.id == group_id)).mappings().first()
    if not row:
        raise DomainError("No se encontró el grupo.", 404)
    ids = (
        conn.execute(
            select(group_students.c.student_id).where(
                group_students.c.group_id == group_id
            )
        )
        .scalars()
        .all()
    )
    schedule_rows = conn.execute(
        select(
            group_weekly_schedules.c.weekday,
            group_weekly_schedules.c.start_time,
            group_weekly_schedules.c.duration_minutes,
        )
        .where(group_weekly_schedules.c.group_id == group_id)
        .order_by(group_weekly_schedules.c.weekday)
    ).all()
    schedule = [
        {"weekday": weekday, "startTime": start_time, "durationMinutes": duration}
        for weekday, start_time, duration in schedule_rows
    ]
    if not schedule:
        schedule = [
            {
                "weekday": row.weekday,
                "startTime": row.start_time,
                "durationMinutes": None,
            }
        ]
    return {
        "id": row.id,
        "name": row.name,
        "level": row.level,
        "modality": row.modality,
        "weekday": schedule[0]["weekday"],
        "startTime": schedule[0]["startTime"],
        "weeklySchedule": schedule,
        "recurrence": row.recurrence,
        "endDate": row.end_date.isoformat() if row.end_date else None,
        "oneOffDate": row.one_off_date.isoformat() if row.one_off_date else None,
        "classType": row.class_type,
        "capacity": row.capacity,
        "studentIds": ids,
        "active": row.active,
    }


def list_groups(engine, search: str = "") -> list[dict]:
    term = normalize_name(search)
    with engine.connect() as conn:
        ids = (
            conn.execute(
                select(groups.c.id)
                .where(groups.c.active.is_(True))
                .order_by(groups.c.weekday, groups.c.start_time, groups.c.name)
            )
            .scalars()
            .all()
        )
        result = [_detail(conn, group_id) for group_id in ids]
        if not term:
            return result
        return [
            group
            for group in result
            if any(
                term in normalize_name(str(group[field]))
                for field in ("name", "level", "modality")
            )
        ]


def create_group(engine, payload: dict) -> dict:
    student_ids = payload.get("studentIds", [])
    with MUTATION_LOCK, engine.begin() as conn:
        chosen = _student_ids(conn, student_ids)
        values = _validate(payload, len(chosen))
        try:
            group_values = {
                key: value for key, value in values.items() if key != "weekly_schedule"
            }
            result = conn.execute(insert(groups).values(**group_values, active=True))
        except IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise DomainError("Ya existe un grupo con ese nombre.", 409) from exc
            raise
        group_id = result.inserted_primary_key[0]
        _store_weekly_schedule(conn, group_id, values["weekly_schedule"])
        for student_id in chosen:
            conn.execute(
                insert(group_students).values(group_id=group_id, student_id=student_id)
            )
        _make_recurrence(conn, group_id, values, now_local().date())
    with engine.connect() as conn:
        return _detail(conn, group_id)


def update_group(
    engine,
    group_id: int,
    payload: dict,
    *,
    audit_actor: Actor | None = None,
    audit_reason: str | None = None,
) -> dict:
    student_ids = payload.get("studentIds", [])
    if audit_actor and audit_actor.role != "administrator":
        raise DomainError("Esta corrección requiere una cuenta Administradora.", 403)
    if audit_actor and not (audit_reason or "").strip():
        raise DomainError("Indica el motivo de la corrección.")
    with MUTATION_LOCK, engine.begin() as conn:
        existing = (
            conn.execute(select(groups).where(groups.c.id == group_id))
            .mappings()
            .first()
        )
        if not existing:
            raise DomainError("No se encontró el grupo.", 404)
        before = _detail(conn, group_id) if audit_actor else None
        chosen = _student_ids(conn, student_ids)
        existing_schedule = conn.execute(
            select(
                group_weekly_schedules.c.weekday,
                group_weekly_schedules.c.duration_minutes,
            ).where(group_weekly_schedules.c.group_id == group_id)
        ).all()
        legacy_duration_days = {
            weekday for weekday, duration in existing_schedule if duration is None
        }
        if not existing_schedule:
            legacy_duration_days.add(existing.weekday)
        values = _validate(
            payload, len(chosen), legacy_duration_days=legacy_duration_days
        )
        occupancy_query = select(sessions.c.id, sessions.c.manual).where(
            sessions.c.group_id == group_id, sessions.c.starts_at > now_local()
        )
        for session_id, manual in conn.execute(occupancy_query):
            referenced = _has_booking_links(conn, session_id)
            if manual or referenced:
                occupied, _old_capacity = occupancy(engine, session_id, conn=conn)
            else:
                excused = set(
                    conn.execute(
                        select(absences.c.student_id).where(
                            absences.c.session_id == session_id,
                            absences.c.status == "accepted",
                        )
                    )
                    .scalars()
                    .all()
                )
                booked_recoveries = conn.execute(
                    select(recoveries.c.id).where(
                        recoveries.c.session_id == session_id,
                        recoveries.c.status == "confirmed",
                    )
                ).all()
                occupied = len(set(chosen) - excused) + len(booked_recoveries)
            if occupied > values["capacity"]:
                raise DomainError(
                    "El aforo no puede quedar por debajo de la ocupación de una sesión futura.",
                    409,
                )
        try:
            group_values = {
                key: value for key, value in values.items() if key != "weekly_schedule"
            }
            conn.execute(
                update(groups).where(groups.c.id == group_id).values(**group_values)
            )
        except IntegrityError as exc:
            raise DomainError("Ya existe un grupo con ese nombre.", 409) from exc
        conn.execute(
            delete(group_students).where(group_students.c.group_id == group_id)
        )
        _store_weekly_schedule(conn, group_id, values["weekly_schedule"])
        for student_id in chosen:
            conn.execute(
                insert(group_students).values(group_id=group_id, student_id=student_id)
            )

        old_future = conn.execute(
            select(sessions.c.id, sessions.c.manual).where(
                sessions.c.group_id == group_id,
                sessions.c.starts_at > now_local(),
            )
        ).all()
        for session_id, manual in old_future:
            if manual or _has_booking_links(conn, session_id):
                continue
            conn.execute(
                delete(session_students).where(
                    session_students.c.session_id == session_id
                )
            )
            conn.execute(delete(sessions).where(sessions.c.id == session_id))
        _make_recurrence(conn, group_id, values, now_local().date())
        upcoming = conn.execute(
            select(sessions.c.id, sessions.c.manual).where(
                sessions.c.group_id == group_id, sessions.c.starts_at > now_local()
            )
        ).all()
        for session_id, manual in upcoming:
            if manual or _has_booking_links(conn, session_id):
                continue
            conn.execute(
                update(sessions)
                .where(sessions.c.id == session_id)
                .values(capacity=values["capacity"])
            )
            refresh_roster(conn, session_id, chosen)
            # Roster changes can interact with preserved absences and recovery bookings.
            occupancy(engine, session_id, conn=conn)
        if audit_actor:
            after = _detail(conn, group_id)
            write_event(
                conn,
                audit_actor,
                action="group_corrected",
                entity_type="group",
                entity_id=group_id,
                reason=audit_reason or "",
                before=before,
                after=after,
            )
    with engine.connect() as conn:
        return _detail(conn, group_id)


def _has_booking_links(conn, session_id: int) -> bool:
    absence = conn.execute(
        select(absences.c.id).where(absences.c.session_id == session_id).limit(1)
    ).first()
    recovery = conn.execute(
        select(recoveries.c.id).where(recoveries.c.session_id == session_id).limit(1)
    ).first()
    return absence is not None or recovery is not None
