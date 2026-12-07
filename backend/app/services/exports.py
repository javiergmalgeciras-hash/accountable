import json
from datetime import UTC, date, datetime, time
from importlib import import_module
from io import BytesIO
from typing import Any

from sqlalchemy import delete, func, insert, select
from sqlalchemy.engine import Engine

from backend.app.db_context import read_only_snapshot
from backend.app.services.common import BUSINESS_ZONE, DomainError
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
        for name, table in COLLECTIONS.items():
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
        parsed = datetime.fromisoformat(str(value))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        parsed = parsed.astimezone(UTC)
        if dialect_name == "sqlite":
            return parsed.astimezone(LOCAL_ZONE).replace(tzinfo=None)
        return parsed
    if isinstance(column.type, Date):
        return date.fromisoformat(str(value))
    if isinstance(column.type, Boolean):
        if not isinstance(value, bool):
            raise TypeError(f"{column.name} debe ser booleano")
        return value
    if isinstance(column.type, Integer):
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{column.name} debe ser entero")
        return value
    if isinstance(column.type, Float):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError(f"{column.name} debe ser numérico")
        return value
    if not isinstance(value, str):
        raise TypeError(f"{column.name} debe ser texto")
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
        key = tuple(row[name] for name in primary_keys)
        if any(value is None for value in key) or key in seen:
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
        if row["class_type"] == "individual":
            if row["capacity"] != 1:
                raise DomainError(f"Una {label} individual debe tener aforo 1.")
        elif row["class_type"] != "group" or row["capacity"] < 2:
            raise DomainError(f"La {label} tiene un tipo de clase o aforo inválido.")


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
    return prepared


def restore_business_backup(engine: Engine, payload: Any) -> None:
    collections = _prepare_restore(payload)
    with engine.begin() as connection:
        for table in BUSINESS_TABLES:
            count = connection.execute(
                select(func.count()).select_from(table)
            ).scalar_one()
            if table is recovery_policy and count == 1:
                seeded_policy = (
                    connection.execute(
                        select(recovery_policy).where(recovery_policy.c.id == 1)
                    )
                    .mappings()
                    .first()
                )
                if (
                    seeded_policy
                    and seeded_policy.notice_hours == 24
                    and seeded_policy.recovery_days == 7
                ):
                    continue
            if count:
                raise DomainError(
                    "El destino debe tener el esquema migrado y estar vacío.", 409
                )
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
        if connection.dialect.name == "postgresql":
            for table in BUSINESS_TABLES:
                for column in table.primary_key.columns:
                    if not column.autoincrement:
                        continue
                    sequence = connection.execute(
                        select(
                            func.pg_get_serial_sequence(
                                f"public.{table.name}", column.name
                            )
                        )
                    ).scalar_one()
                    if sequence:
                        maximum = connection.execute(
                            select(func.max(column)).select_from(table)
                        ).scalar_one()
                        connection.execute(
                            select(
                                func.setval(sequence, maximum or 1, maximum is not None)
                            )
                        )
