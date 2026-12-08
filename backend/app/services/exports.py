import json
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from importlib import import_module
from io import BytesIO
from typing import Any

from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.engine import Engine

from backend.app.db_context import read_only_snapshot
from backend.app.services.common import (
    BUSINESS_ZONE,
    DomainError,
    as_instant,
    subtract_elapsed,
)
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
    recovery_policy,
    session_students,
    sessions,
    students,
)

SCHEMA_VERSION = 1
BUSINESS_TABLES = (
    application_accounts,
    students,
    groups,
    group_weekly_schedules,
    group_students,
    sessions,
    session_students,
    absences,
    recovery_entitlements,
    recoveries,
    calendar_days,
    recovery_policy,
    audit_events,
)
RESTORE_ORDER = (
    students,
    groups,
    sessions,
    application_accounts,
    group_weekly_schedules,
    group_students,
    session_students,
    absences,
    recovery_entitlements,
    recoveries,
    calendar_days,
    recovery_policy,
    audit_events,
)
COLLECTIONS = {
    "applicationAccounts": application_accounts,
    "students": students,
    "groups": groups,
    "groupWeeklySchedules": group_weekly_schedules,
    "groupStudents": group_students,
    "sessions": sessions,
    "sessionStudents": session_students,
    "absences": absences,
    "recoveryEntitlements": recovery_entitlements,
    "recoveries": recoveries,
    "calendarDays": calendar_days,
    "recoveryPolicy": recovery_policy,
    "auditEvents": audit_events,
}
ACCOUNT_AUTH_COLUMN = "auth_user_id"
LOCAL_ZONE = BUSINESS_ZONE


def _utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=LOCAL_ZONE)
    return value.astimezone(UTC)


def _serialize(value: Any) -> Any:
    if isinstance(value, datetime):
        return _utc_datetime(value).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _generated_at(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC).replace(microsecond=0)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC).replace(microsecond=0)


def _snapshot(engine: Engine, generated_at: datetime | None = None) -> dict:
    timestamp = _generated_at(generated_at).isoformat().replace("+00:00", "Z")
    collections: dict[str, list[dict[str, Any]]] = {}
    with read_only_snapshot(), engine.connect() as connection, connection.begin():
        if connection.dialect.name == "sqlite":
            # sqlite3's legacy transaction mode does not start a database
            # transaction for SELECT. Begin explicitly so every collection
            # observes the same snapshot if another connection writes.
            connection.exec_driver_sql("BEGIN")
        for name, table in COLLECTIONS.items():
            if (
                name == "applicationAccounts"
                and connection.dialect.name == "postgresql"
            ):
                rows = connection.execute(
                    text("SELECT * FROM public.app_export_accounts() ORDER BY id")
                ).mappings()
                collections[name] = [
                    {key: _serialize(value) for key, value in row.items()}
                    for row in rows
                ]
                continue
            columns = [
                column
                for column in table.columns
                if not (
                    table is application_accounts and column.name == ACCOUNT_AUTH_COLUMN
                )
            ]
            rows = connection.execute(
                select(*columns).order_by(*table.primary_key.columns)
            ).mappings()
            collections[name] = [
                {key: _serialize(value) for key, value in row.items()} for row in rows
            ]
    return {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": timestamp,
        **collections,
    }


def export_json(
    engine: Engine, generated_at: datetime | None = None
) -> tuple[bytes, str]:
    payload = _snapshot(engine, generated_at)
    timestamp = payload["generatedAt"].replace("-", "").replace(":", "")
    timestamp = timestamp.replace("Z", "Z").replace(".", "")
    filename = f"belen-pilates-backup-v1-{timestamp}.json"
    return (
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        filename,
    )


def _xlsx_cell(worksheet, row: int, column: int, value: Any, source_type) -> None:
    from sqlalchemy import Boolean, Date, DateTime, Float, Integer

    if value is None:
        worksheet.write_blank(row, column, None)
    elif isinstance(source_type, DateTime):
        timestamp = datetime.fromisoformat(value)
        timestamp = timestamp.astimezone(UTC).replace(tzinfo=None)
        worksheet.write_datetime(row, column, timestamp)
    elif isinstance(source_type, Date):
        timestamp = datetime.combine(date.fromisoformat(value), time.min)
        worksheet.write_datetime(row, column, timestamp)
    elif isinstance(source_type, Boolean):
        worksheet.write_boolean(row, column, bool(value))
    elif isinstance(source_type, (Integer, Float)):
        worksheet.write_number(row, column, value)
    else:
        worksheet.write_string(row, column, str(value))


def export_xlsx(
    engine: Engine, generated_at: datetime | None = None
) -> tuple[bytes, str]:
    xlsxwriter: Any
    try:
        xlsxwriter = import_module("xlsxwriter")
    except ImportError as exc:
        raise DomainError(
            "XlsxWriter no está instalado en este servicio.", 503
        ) from exc

    payload = _snapshot(engine, generated_at)
    timestamp = payload["generatedAt"].replace("-", "").replace(":", "")
    timestamp = timestamp.replace("Z", "Z").replace(".", "")
    filename = f"belen-pilates-export-{timestamp}.xlsx"
    output = BytesIO()
    workbook = xlsxwriter.Workbook(
        output,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
        },
    )
    header = workbook.add_format({"bold": True})
    date_format = workbook.add_format({"num_format": "yyyy-mm-dd"})
    datetime_format = workbook.add_format({"num_format": "yyyy-mm-dd hh:mm:ss"})
    meta = workbook.add_worksheet("BackupInfo")
    meta.write_string(0, 0, "schemaVersion", header)
    meta.write_number(0, 1, SCHEMA_VERSION)
    meta.write_string(1, 0, "generatedAt", header)
    meta.write_string(1, 1, payload["generatedAt"])
    sheet_names = {
        "applicationAccounts": "Accounts",
        "students": "Students",
        "groups": "Groups",
        "groupWeeklySchedules": "GroupSchedules",
        "groupStudents": "GroupStudents",
        "sessions": "Sessions",
        "sessionStudents": "SessionStudents",
        "absences": "Absences",
        "recoveryEntitlements": "RecoveryRights",
        "recoveries": "Recoveries",
        "calendarDays": "CalendarDays",
        "recoveryPolicy": "Policy",
        "auditEvents": "Audit",
    }
    for collection_name, table in COLLECTIONS.items():
        worksheet = workbook.add_worksheet(sheet_names[collection_name])
        columns = [
            column
            for column in table.columns
            if not (
                table is application_accounts and column.name == ACCOUNT_AUTH_COLUMN
            )
        ]
        for column_index, column in enumerate(columns):
            worksheet.write_string(0, column_index, column.name, header)
        for row_index, values in enumerate(payload[collection_name], start=1):
            for column_index, column in enumerate(columns):
                _xlsx_cell(
                    worksheet,
                    row_index,
                    column_index,
                    values[column.name],
                    column.type,
                )
        worksheet.freeze_panes(1, 0)
        worksheet.autofilter(
            0, 0, max(0, len(payload[collection_name])), len(columns) - 1
        )
        worksheet.set_column(0, max(0, len(columns) - 1), 18)
        for column_index, column in enumerate(columns):
            if column.type.__class__.__name__ == "DateTime":
                worksheet.set_column(column_index, column_index, 22, datetime_format)
            elif column.type.__class__.__name__ == "Date":
                worksheet.set_column(column_index, column_index, 14, date_format)
    workbook.close()
    return output.getvalue(), filename


def _parse_value(value: Any, column, dialect_name: str) -> Any:
    from sqlalchemy import Boolean, Date, DateTime, Float, Integer

    if value is None:
        return None
    if isinstance(column.type, DateTime):
        try:
            parsed = datetime.fromisoformat(str(value))
        except ValueError as exc:
            raise DomainError(f"{column.name} debe ser una fecha válida.") from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        parsed = parsed.astimezone(UTC)
        if dialect_name == "sqlite":
            return parsed.astimezone(LOCAL_ZONE).replace(tzinfo=None)
        return parsed
    if isinstance(column.type, Date):
        try:
            return date.fromisoformat(str(value))
        except ValueError as exc:
            raise DomainError(f"{column.name} debe ser una fecha válida.") from exc
    if isinstance(column.type, Boolean):
        if not isinstance(value, bool):
            raise DomainError(f"{column.name} debe ser booleano.")
        return value
    if isinstance(column.type, Integer):
        if not isinstance(value, int) or isinstance(value, bool):
            raise DomainError(f"{column.name} debe ser entero.")
        return value
    if isinstance(column.type, Float):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise DomainError(f"{column.name} debe ser numérico.")
        return value
    if not isinstance(value, str):
        raise DomainError(f"{column.name} debe ser texto.")
    return value


def _validate_restore_header(payload: Any) -> None:
    if not isinstance(payload, dict) or payload.get("schemaVersion") != SCHEMA_VERSION:
        raise DomainError("La versión de la copia no está admitida.")
    if not isinstance(payload.get("generatedAt"), str):
        raise DomainError("La copia no incluye la fecha de generación.")
    try:
        datetime.fromisoformat(payload["generatedAt"])
    except ValueError as exc:
        raise DomainError("La fecha de generación de la copia no es válida.") from exc
    if set(payload) != {"schemaVersion", "generatedAt", *COLLECTIONS}:
        raise DomainError("La copia no contiene el conjunto completo de colecciones.")


def _prepare_collection(collection_name: str, table, rows: Any) -> list[dict[str, Any]]:
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise DomainError(f"La colección {collection_name} no es válida.")
    expected = {
        column.name
        for column in table.columns
        if not (table is application_accounts and column.name == ACCOUNT_AUTH_COLUMN)
    }
    primary_keys = [column.name for column in table.primary_key.columns]
    seen: set[tuple[Any, ...]] = set()
    for row in rows:
        if set(row) != expected:
            raise DomainError(
                f"Una fila de {collection_name} tiene campos inesperados."
            )
        if any(
            not isinstance(value, (str, int, float, bool, type(None)))
            for value in row.values()
        ):
            raise DomainError(
                f"Una fila de {collection_name} contiene valores inválidos."
            )
        key = tuple(row[name] for name in primary_keys)
        if any(value is None for value in key):
            raise DomainError(f"La colección {collection_name} contiene IDs repetidos.")
        if any(
            not isinstance(value, (str, int)) or isinstance(value, bool)
            for value in key
        ):
            raise DomainError(f"La colección {collection_name} contiene IDs inválidos.")
        if key in seen:
            raise DomainError(f"La colección {collection_name} contiene IDs repetidos.")
        seen.add(key)
    return rows


def _validate_restore_accounts(accounts: list[dict[str, Any]]) -> None:
    for account in accounts:
        if account["role"] not in {"administrator", "student"}:
            raise DomainError("La copia contiene un rol desconocido.")
        if account["role"] == "administrator" and account["student_id"] is not None:
            raise DomainError(
                "La cuenta Administradora tiene un vínculo de alumno inválido."
            )
        if account["role"] == "student" and account["student_id"] is None:
            raise DomainError("La cuenta Alumno no tiene un vínculo de alumno.")


def _validate_class_type(rows: list[dict[str, Any]], label: str) -> None:
    for row in rows:
        class_type = row["class_type"]
        capacity = row["capacity"]
        if not isinstance(class_type, str) or type(capacity) is not int:
            raise DomainError(f"La {label} tiene un tipo de clase o aforo inválido.")
        if class_type == "individual" and capacity != 1:
            raise DomainError(f"Una {label} individual debe tener aforo 1.")
        if class_type == "group" and capacity < 2:
            raise DomainError(f"Una {label} grupal debe tener aforo mayor a 1.")
        if class_type not in {"individual", "group"}:
            raise DomainError(f"La {label} tiene un tipo de clase o aforo inválido.")


def _local_datetime(value: Any, label: str) -> datetime:
    if not isinstance(value, str):
        raise DomainError(f"La fecha de {label} no es válida.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise DomainError(f"La fecha de {label} no es válida.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=LOCAL_ZONE)
    return parsed.astimezone(LOCAL_ZONE)


def _validate_restore_entitlements(
    rows: list[dict[str, Any]],
) -> tuple[dict[Any, dict[str, Any]], dict[Any, dict[str, Any]]]:
    entitlements_by_id = {row["id"]: row for row in rows}
    entitlements_by_absence: dict[Any, dict[str, Any]] = {}
    for entitlement in rows:
        absence_id = entitlement["absence_id"]
        if absence_id in entitlements_by_absence:
            raise DomainError("La copia contiene más de un derecho por ausencia.")
        entitlements_by_absence[absence_id] = entitlement
        if entitlement["status"] not in {
            "available",
            "consumed",
            "expired",
            "revoked",
        }:
            raise DomainError("La copia contiene un estado de derecho desconocido.")
        if (
            type(entitlement["notice_hours"]) is not int
            or entitlement["notice_hours"] < 0
            or type(entitlement["recovery_days"]) is not int
            or entitlement["recovery_days"] <= 0
        ):
            raise DomainError("La política guardada en un derecho no es válida.")
        try:
            date.fromisoformat(str(entitlement["expires_on"]))
        except ValueError as exc:
            raise DomainError("La fecha límite de un derecho no es válida.") from exc
    return entitlements_by_id, entitlements_by_absence


def _validate_restore_absences(
    rows: list[dict[str, Any]],
    assignments: list[dict[str, Any]],
    entitlements_by_absence: dict[Any, dict[str, Any]],
) -> dict[Any, dict[str, Any]]:
    absences_by_id = {row["id"]: row for row in rows}
    assigned_pairs = {(row["session_id"], row["student_id"]) for row in assignments}
    for absence in rows:
        if absence["status"] not in {"accepted", "rejected", "revoked"}:
            raise DomainError("La copia contiene un estado de ausencia desconocido.")
        if (
            absence["status"] == "accepted"
            and (
                absence["session_id"],
                absence["student_id"],
            )
            not in assigned_pairs
        ):
            raise DomainError("Una ausencia aceptada no corresponde a una asignación.")
        entitlement = entitlements_by_absence.get(absence["id"])
        if absence["status"] == "revoked" and (
            entitlement is None or entitlement["status"] != "revoked"
        ):
            raise DomainError(
                "Una ausencia revocada debe conservar su derecho revocado."
            )
        if (
            absence["status"] == "accepted"
            and entitlement is not None
            and entitlement["status"] == "revoked"
        ):
            raise DomainError(
                "Una ausencia aceptada no puede tener el derecho revocado."
            )
        if absence["status"] == "rejected" and entitlement is not None:
            raise DomainError("Una ausencia rechazada no puede tener un derecho.")
    return absences_by_id


def _validate_recovery_target(
    recovery: dict[str, Any],
    entitlement: dict[str, Any],
    absence: dict[str, Any],
    origin: dict[str, Any],
    target: dict[str, Any],
) -> None:
    if (
        entitlement["absence_id"] != recovery["absence_id"]
        or entitlement["status"] != "consumed"
    ):
        raise DomainError(
            "Una reserva no coincide con su ausencia y derecho consumido."
        )
    if target["class_type"] != origin["class_type"]:
        raise DomainError("Una recuperación debe conservar el tipo de clase.")
    origin_start = _local_datetime(origin["starts_at"], "la clase original")
    target_start = _local_datetime(target["starts_at"], "la clase reservada")
    expires_on = date.fromisoformat(str(entitlement["expires_on"]))
    if target_start.date() < origin_start.date() or target_start.date() > expires_on:
        raise DomainError("Una recuperación está fuera del período de su derecho.")
    duration = origin["duration_minutes"]
    if target_start.date() == origin_start.date() and (
        duration is None
        or as_instant(target_start)
        <= as_instant(origin_start) + timedelta(minutes=duration)
    ):
        raise DomainError(
            "Una recuperación del mismo día debe empezar tras la clase original."
        )


def _validate_restore_recoveries(
    rows: list[dict[str, Any]],
    absences_by_id: dict[Any, dict[str, Any]],
    sessions_by_id: dict[Any, dict[str, Any]],
    entitlements_by_id: dict[Any, dict[str, Any]],
    occupancy: Counter,
) -> Counter:
    recovery_counts = Counter()
    for recovery in rows:
        if recovery["status"] != "confirmed":
            raise DomainError("La copia contiene un estado de reserva desconocido.")
        entitlement = entitlements_by_id.get(recovery["entitlement_id"])
        absence = absences_by_id.get(recovery["absence_id"])
        origin = sessions_by_id.get(absence["session_id"]) if absence else None
        target = sessions_by_id.get(recovery["session_id"])
        if entitlement is None or absence is None or origin is None or target is None:
            raise DomainError("Una reserva contiene referencias incompletas.")
        _validate_recovery_target(recovery, entitlement, absence, origin, target)
        recovery_counts[entitlement["id"]] += 1
        occupancy[recovery["session_id"]] += 1
    return recovery_counts


def _validate_restore_occupancy(
    sessions_by_id: dict[Any, dict[str, Any]],
    occupancy: Counter,
) -> None:
    for session in sessions_by_id.values():
        occupied = occupancy[session["id"]]
        if occupied < 0 or occupied > session["capacity"]:
            raise DomainError(
                "La copia contiene una ocupación incompatible con el aforo."
            )


def _validate_restore_state(collections: dict[str, list[dict[str, Any]]]) -> None:
    sessions_by_id = {row["id"]: row for row in collections["sessions"]}
    entitlements_by_id, entitlements_by_absence = _validate_restore_entitlements(
        collections["recoveryEntitlements"]
    )
    absences_by_id = _validate_restore_absences(
        collections["absences"],
        collections["sessionStudents"],
        entitlements_by_absence,
    )
    for entitlement in entitlements_by_id.values():
        absence = absences_by_id.get(entitlement["absence_id"])
        origin = sessions_by_id.get(absence["session_id"]) if absence else None
        if absence is None or origin is None:
            raise DomainError("Un derecho contiene referencias incompletas.")
        origin_start = _local_datetime(origin["starts_at"], "la clase original")
        expected_expiry = origin_start.date() + timedelta(
            days=entitlement["recovery_days"]
        )
        expires_on = date.fromisoformat(str(entitlement["expires_on"]))
        if expires_on != expected_expiry:
            raise DomainError(
                "El vencimiento del derecho no coincide con su plazo guardado."
            )
        registered_at = _local_datetime(absence["registered_at"], "el aviso")
        notice_cutoff = subtract_elapsed(
            origin_start, timedelta(hours=entitlement["notice_hours"])
        )
        if (
            absence["status"] not in {"accepted", "revoked"}
            or as_instant(registered_at) >= as_instant(origin_start)
            or as_instant(registered_at) > as_instant(notice_cutoff)
        ):
            raise DomainError(
                "El derecho no corresponde a una ausencia elegible por preaviso."
            )
    occupancy = Counter(row["session_id"] for row in collections["sessionStudents"])
    occupancy.subtract(
        row["session_id"]
        for row in collections["absences"]
        if row["status"] == "accepted"
    )
    recovery_counts = _validate_restore_recoveries(
        collections["recoveries"],
        absences_by_id,
        sessions_by_id,
        entitlements_by_id,
        occupancy,
    )

    for entitlement in collections["recoveryEntitlements"]:
        count = recovery_counts[entitlement["id"]]
        if (entitlement["status"] == "consumed") != (count == 1) or count > 1:
            raise DomainError("El estado del derecho no coincide con sus reservas.")

    _validate_restore_occupancy(sessions_by_id, occupancy)


def _prepare_restore(payload: Any) -> dict[str, list[dict[str, Any]]]:
    _validate_restore_header(payload)
    prepared = {
        collection_name: _prepare_collection(
            collection_name, table, payload[collection_name]
        )
        for collection_name, table in COLLECTIONS.items()
    }
    _validate_restore_accounts(prepared["applicationAccounts"])
    _validate_class_type(prepared["groups"], "clase")
    _validate_class_type(prepared["sessions"], "sesión")
    _validate_restore_state(prepared)
    return prepared


def _lock_restore_destination(connection) -> None:
    if connection.dialect.name == "postgresql":
        tables = ", ".join(f'public."{table.name}"' for table in BUSINESS_TABLES)
        connection.exec_driver_sql(f"LOCK TABLE {tables} IN ACCESS EXCLUSIVE MODE")
    elif connection.dialect.name == "sqlite":
        # Prevent another local writer from changing the empty-destination
        # check before this all-or-nothing restore commits.
        connection.exec_driver_sql("BEGIN IMMEDIATE")


def _is_default_seed_policy(connection) -> bool:
    seeded_policy = (
        connection.execute(select(recovery_policy).where(recovery_policy.c.id == 1))
        .mappings()
        .first()
    )
    return bool(
        seeded_policy
        and seeded_policy.notice_hours == 24
        and seeded_policy.recovery_days == 7
    )


def _ensure_restore_destination_empty(connection) -> None:
    for table in BUSINESS_TABLES:
        count = connection.execute(select(func.count()).select_from(table)).scalar_one()
        if (
            table is recovery_policy
            and count == 1
            and _is_default_seed_policy(connection)
        ):
            continue
        if count:
            raise DomainError(
                "El destino debe tener el esquema migrado y estar vacío.", 409
            )


def _restore_collections(
    connection, collections: dict[str, list[dict[str, Any]]]
) -> None:
    connection.execute(delete(recovery_policy))
    for table in RESTORE_ORDER:
        collection_name = next(
            name for name, candidate in COLLECTIONS.items() if candidate is table
        )
        rows = []
        for item in collections[collection_name]:
            values = {
                column.name: _parse_value(
                    item[column.name], column, connection.dialect.name
                )
                for column in table.columns
                if column.name in item
            }
            if table is application_accounts:
                values[ACCOUNT_AUTH_COLUMN] = None
                values["active"] = False
                values["must_change_password"] = True
            rows.append(values)
        if rows:
            connection.execute(insert(table), rows)


def _reset_postgres_sequences(connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    for table in BUSINESS_TABLES:
        for column in table.primary_key.columns:
            if not column.autoincrement:
                continue
            sequence = connection.execute(
                select(func.pg_get_serial_sequence(f"public.{table.name}", column.name))
            ).scalar_one()
            if sequence:
                maximum = connection.execute(
                    select(func.max(column)).select_from(table)
                ).scalar_one()
                connection.execute(
                    select(func.setval(sequence, maximum or 1, maximum is not None))
                )


def restore_business_backup(engine: Engine, payload: Any) -> None:
    collections = _prepare_restore(payload)
    with engine.connect() as connection, connection.begin():
        _lock_restore_destination(connection)
        _ensure_restore_destination_empty(connection)
        _restore_collections(connection, collections)
        _reset_postgres_sequences(connection)
