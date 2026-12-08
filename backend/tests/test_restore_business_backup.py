import json
from collections import Counter
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app.database import make_engine, upgrade_database
from backend.app.seed import seed_data
from backend.app.services import exports
from backend.app.services.common import DomainError
from backend.app.tables import application_accounts, audit_events, students


def test_json_business_backup_restores_ids_and_disables_auth_links(
    client, engine, tmp_path, fixed_clock
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    destination_url = f"sqlite:///{(tmp_path / 'restore.sqlite').as_posix()}"
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        exports.restore_business_backup(destination, json.loads(content))
        with destination.connect() as connection:
            student_count = connection.execute(
                select(func.count()).select_from(students)
            ).scalar_one()
            account = connection.execute(select(application_accounts)).mappings().one()
            audit_count = connection.execute(
                select(func.count()).select_from(audit_events)
            ).scalar_one()
        assert student_count == 60
        assert account["id"] == "00000000-0000-4000-8000-000000000001"
        assert account["auth_user_id"] is None
        assert account["active"] is False
        assert account["must_change_password"] is True
        assert audit_count == 0
    finally:
        destination.dispose()


def test_restore_rejects_unknown_schema_and_nonempty_destination(
    client, engine, tmp_path, fixed_clock
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    payload = json.loads(content)
    payload["schemaVersion"] = 999
    destination_url = f"sqlite:///{(tmp_path / 'invalid-restore.sqlite').as_posix()}"
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        with pytest.raises(DomainError, match="versión"):
            exports.restore_business_backup(destination, payload)
        seed_data(destination, fixed_clock)
        with pytest.raises(DomainError, match="vacío"):
            exports.restore_business_backup(destination, json.loads(content))
        with destination.connect() as connection:
            assert (
                connection.execute(
                    select(func.count()).select_from(students)
                ).scalar_one()
                == 60
            )
    finally:
        destination.dispose()


def test_restore_rolls_back_invalid_foreign_keys_without_partial_data(
    client, engine, tmp_path, fixed_clock
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    payload = json.loads(content)
    payload["groupStudents"][0]["student_id"] = 99999
    destination_url = f"sqlite:///{(tmp_path / 'rollback-restore.sqlite').as_posix()}"
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        with pytest.raises(IntegrityError):
            exports.restore_business_backup(destination, payload)
        with destination.connect() as connection:
            assert (
                connection.execute(
                    select(func.count()).select_from(students)
                ).scalar_one()
                == 0
            )
    finally:
        destination.dispose()


@pytest.mark.parametrize("corruption", ["duplicate", "incomplete"])
def test_restore_rejects_duplicate_ids_and_incomplete_backups(
    client, engine, tmp_path, fixed_clock, corruption
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    payload = json.loads(content)
    if corruption == "duplicate":
        payload["students"].append(dict(payload["students"][0]))
        expected_message = "IDs repetidos"
    else:
        del payload["auditEvents"]
        expected_message = "conjunto completo"

    destination_url = f"sqlite:///{(tmp_path / 'invalid-structure.sqlite').as_posix()}"
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        with pytest.raises(DomainError, match=expected_message):
            exports.restore_business_backup(destination, payload)
        with destination.connect() as connection:
            assert (
                connection.execute(
                    select(func.count()).select_from(students)
                ).scalar_one()
                == 0
            )
    finally:
        destination.dispose()


@pytest.mark.parametrize("corruption", ["capacity", "entitlement"])
def test_restore_rejects_inconsistent_capacity_or_recovery_state(
    client, engine, tmp_path, fixed_clock, corruption
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    payload = json.loads(content)
    if corruption == "capacity":
        assigned = Counter(row["session_id"] for row in payload["sessionStudents"])
        excused = Counter(
            row["session_id"]
            for row in payload["absences"]
            if row["status"] == "accepted"
        )
        recovered = Counter(
            row["session_id"]
            for row in payload["recoveries"]
            if row["status"] == "confirmed"
        )
        capacity_was_lowered = False
        for session in payload["sessions"]:
            occupancy = (
                assigned[session["id"]]
                - excused[session["id"]]
                + recovered[session["id"]]
            )
            if session["class_type"] == "group" and occupancy > 2:
                session["capacity"] = 2
                capacity_was_lowered = True
                break
        assert capacity_was_lowered, (
            "El seed debe tener una sesión grupal con más de dos plazas ocupadas."
        )
        expected_message = "aforo"
    else:
        assert payload["recoveries"]
        entitlement_id = payload["recoveries"][0]["entitlement_id"]
        next(
            row
            for row in payload["recoveryEntitlements"]
            if row["id"] == entitlement_id
        )["status"] = "available"
        expected_message = "derecho consumido"

    destination_url = (
        f"sqlite:///{(tmp_path / 'inconsistent-restore.sqlite').as_posix()}"
    )
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        with pytest.raises(DomainError, match=expected_message):
            exports.restore_business_backup(destination, payload)
        with destination.connect() as connection:
            assert (
                connection.execute(
                    select(func.count()).select_from(students)
                ).scalar_one()
                == 0
            )
    finally:
        destination.dispose()


@pytest.mark.parametrize("corruption", ["expiry", "notice"])
def test_restore_rejects_ineligible_recovery_entitlement(
    client, engine, tmp_path, fixed_clock, corruption
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    payload = json.loads(content)
    entitlement = payload["recoveryEntitlements"][0]
    absence = next(
        row for row in payload["absences"] if row["id"] == entitlement["absence_id"]
    )
    origin = next(
        row for row in payload["sessions"] if row["id"] == absence["session_id"]
    )
    if corruption == "expiry":
        entitlement["expires_on"] = "2099-12-31"
        expected_message = "vencimiento"
    else:
        absence["registered_at"] = origin["starts_at"]
        expected_message = "preaviso"

    destination_url = (
        f"sqlite:///{(tmp_path / f'ineligible-{corruption}.sqlite').as_posix()}"
    )
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        with pytest.raises(DomainError, match=expected_message):
            exports.restore_business_backup(destination, payload)
        with destination.connect() as connection:
            assert (
                connection.execute(
                    select(func.count()).select_from(students)
                ).scalar_one()
                == 0
            )
    finally:
        destination.dispose()


def test_restore_rejects_same_day_recovery_before_elapsed_class_end_across_dst(
    client, engine, tmp_path, fixed_clock
):
    seed_data(engine, fixed_clock)
    content, _filename = exports.export_json(engine)
    payload = json.loads(content)
    recovery = payload["recoveries"][0]
    absence = next(
        row for row in payload["absences"] if row["id"] == recovery["absence_id"]
    )
    origin = next(
        row for row in payload["sessions"] if row["id"] == absence["session_id"]
    )
    target = next(
        row for row in payload["sessions"] if row["id"] == recovery["session_id"]
    )
    assert origin["class_type"] == target["class_type"]

    origin["starts_at"] = "2026-03-29T01:30:00"
    origin["duration_minutes"] = 60
    target["starts_at"] = "2026-03-29T03:00:00"
    entitlement = next(
        row
        for row in payload["recoveryEntitlements"]
        if row["id"] == recovery["entitlement_id"]
    )
    entitlement["expires_on"] = (
        date(2026, 3, 29) + timedelta(days=entitlement["recovery_days"])
    ).isoformat()
    absence["registered_at"] = "2026-03-28T00:00:00+01:00"

    destination_url = f"sqlite:///{(tmp_path / 'dst-restore.sqlite').as_posix()}"
    upgrade_database(destination_url)
    destination = make_engine(destination_url)
    try:
        with pytest.raises(DomainError, match="mismo día"):
            exports.restore_business_backup(destination, payload)
        with destination.connect() as connection:
            assert (
                connection.execute(
                    select(func.count()).select_from(students)
                ).scalar_one()
                == 0
            )
    finally:
        destination.dispose()
