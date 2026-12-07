import json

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
