import importlib.util
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text

from backend.app.database import upgrade_database
from backend.app.preflight import check_local_sqlite


def test_preflight_cli_reports_only_student_id_and_issue_kind(
    tmp_path, monkeypatch, capsys
):
    script = Path("scripts/preflight_local_sqlite.py").resolve()
    spec = importlib.util.spec_from_file_location("preflight_local_sqlite", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    database_path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database_path) as connection:
        connection.execute("CREATE TABLE students (id INTEGER, phone TEXT)")
        connection.execute("INSERT INTO students VALUES (23, 'phone-private-123')")
    monkeypatch.setattr(
        module,
        "database_url",
        lambda: f"sqlite:///{database_path.as_posix()}",
    )
    monkeypatch.setattr(module, "_ROOT", tmp_path)

    assert module.main() == 1
    output = capsys.readouterr().out
    assert "Alumno 23: invalid_phone" in output
    assert "phone-private-123" not in output


def _legacy_database(path):
    db_url = f"sqlite:///{path.as_posix()}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", db_url)
    from alembic import command

    command.upgrade(config, "0004_session_tags")
    return db_url


def _insert_student_rows(db_url, rows):
    engine = create_engine(db_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO students "
                "(id, name, normalized_name, phone, active, created_at) "
                "VALUES (:id, :name, :normalized, :phone, 1, :created)"
            ),
            [
                {
                    "id": student_id,
                    "name": f"Alumno {student_id}",
                    "normalized": f"alumno {student_id}",
                    "phone": phone,
                    "created": datetime(2026, 11, 17, 12, 0),
                }
                for student_id, phone in rows
            ],
        )
    engine.dispose()


def test_preflight_reports_bad_rows_without_changing_pii_or_schema(tmp_path):
    path = tmp_path / "legacy.sqlite"
    db_url = _legacy_database(path)
    _insert_student_rows(
        db_url,
        [
            (1, None),
            (2, "not-a-phone"),
            (3, "612 345 678"),
            (4, "+34 612345678"),
        ],
    )

    issues = check_local_sqlite(path)
    assert issues == [
        {"studentId": 1, "kind": "missing_phone"},
        {"studentId": 2, "kind": "invalid_phone"},
        {"studentId": 4, "kind": "duplicate_phone_e164"},
    ]
    engine = create_engine(db_url)
    with engine.connect() as connection:
        phone_values = (
            connection.execute(text("SELECT phone FROM students ORDER BY id"))
            .scalars()
            .all()
        )
        version = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    engine.dispose()
    assert phone_values == [None, "not-a-phone", "612 345 678", "+34 612345678"]
    assert version == "0004_session_tags"

    with pytest.raises(ValueError, match="se detuvo antes de DDL"):
        upgrade_database(db_url)
    engine = create_engine(db_url)
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == version
        )
    engine.dispose()


def test_preflight_accepts_existing_valid_unique_phone_values(tmp_path):
    path = tmp_path / "valid.sqlite"
    db_url = _legacy_database(path)
    _insert_student_rows(db_url, [(1, "612 345 678"), (2, "+34 911 234 567")])

    assert check_local_sqlite(path) == []
    upgrade_database(db_url)

    engine = create_engine(db_url)
    with engine.connect() as connection:
        phones = (
            connection.execute(text("SELECT phone FROM students ORDER BY id"))
            .scalars()
            .all()
        )
        version = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
    engine.dispose()
    assert phones == ["+34612345678", "+34911234567"]
    assert version == "0007_verified_request_identity"
