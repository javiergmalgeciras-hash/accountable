import importlib.util
import json
from datetime import UTC, datetime
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from sqlalchemy import insert, select, update

from backend.app.database import make_engine
from backend.app.seed import seed_data
from backend.app.services import exports
from backend.app.tables import students


def test_json_export_is_complete_dated_and_excludes_auth_secrets(
    client, engine, fixed_clock
):
    seed_data(engine, fixed_clock)
    with engine.begin() as connection:
        connection.execute(
            insert(students).values(
                name='=HYPERLINK("https://example.test")',
                normalized_name='=hyperlink("https://example.test")',
                phone="+34600000999",
                active=True,
                created_at=fixed_clock,
            )
        )

    content, filename = exports.export_json(
        engine, datetime(2026, 12, 7, 10, 11, 12, tzinfo=UTC)
    )
    payload = json.loads(content)

    assert filename == "belen-pilates-backup-v1-20261207T101112Z.json"
    assert payload["schemaVersion"] == 1
    assert payload["generatedAt"] == "2026-12-07T10:11:12Z"
    assert {
        "applicationAccounts",
        "students",
        "groups",
        "groupWeeklySchedules",
        "groupStudents",
        "sessions",
        "sessionStudents",
        "absences",
        "recoveryEntitlements",
        "recoveries",
        "calendarDays",
        "recoveryPolicy",
        "auditEvents",
    } <= payload.keys()
    assert payload["applicationAccounts"]
    assert all(
        "auth_user_id" not in account for account in payload["applicationAccounts"]
    )
    assert all(
        not {"password", "password_hash", "access_token", "refresh_token"}.intersection(
            account
        )
        for account in payload["applicationAccounts"]
    )
    assert "=HYPERLINK" in content.decode("utf-8")
    assert "synthetic-access-token" not in content.decode("utf-8")


def test_json_export_keeps_one_sqlite_snapshot_during_a_concurrent_write(
    client, engine, db_url, fixed_clock, monkeypatch
):
    seed_data(engine, fixed_clock)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
        connection.commit()
        original_name = connection.execute(
            select(students.c.name).where(students.c.id == 1)
        ).scalar_one()

    writer_engine = make_engine(db_url)
    original_serialize = exports._serialize
    writer_has_updated = False

    def update_student_after_snapshot_starts(value):
        nonlocal writer_has_updated
        if not writer_has_updated:
            writer_has_updated = True
            with writer_engine.begin() as writer:
                writer.execute(
                    update(students)
                    .where(students.c.id == 1)
                    .values(name="Nombre posterior", normalized_name="nombre posterior")
                )
        return original_serialize(value)

    monkeypatch.setattr(exports, "_serialize", update_student_after_snapshot_starts)
    try:
        content, _filename = exports.export_json(engine)
        payload = json.loads(content)
        exported_name = next(
            row["name"] for row in payload["students"] if row["id"] == 1
        )
        assert writer_has_updated
        assert exported_name == original_name
        with writer_engine.connect() as writer:
            assert (
                writer.execute(
                    select(students.c.name).where(students.c.id == 1)
                ).scalar_one()
                == "Nombre posterior"
            )
    finally:
        writer_engine.dispose()


@pytest.mark.skipif(
    importlib.util.find_spec("xlsxwriter") is None,
    reason="XlsxWriter no está disponible en este entorno.",
)
def test_xlsx_export_writes_untrusted_text_as_plain_cells(client, engine, fixed_clock):
    seed_data(engine, fixed_clock)
    untrusted_values = [
        "=1+1",
        "+1+1",
        "-1+1",
        "@SUM(A1:A2)",
        "\t=1+1",
        "\r=1+1",
        "\n=1+1",
        "https://example.test",
    ]
    with engine.begin() as connection:
        connection.execute(
            insert(students),
            [
                {
                    "name": value,
                    "normalized_name": value.casefold(),
                    "phone": f"+34600000{index:04d}",
                    "active": True,
                    "created_at": fixed_clock,
                }
                for index, value in enumerate(untrusted_values, start=1)
            ],
        )

    content, filename = exports.export_xlsx(
        engine, datetime(2026, 12, 7, 10, 11, 12, tzinfo=UTC)
    )

    assert filename.endswith("20261207T101112Z.xlsx")
    with ZipFile(BytesIO(content)) as archive:
        xml_files = [
            archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")
        ]
        all_xml = "".join(xml_files)
        assert "<f" not in all_xml
        assert "<hyperlinks" not in all_xml
        assert "https://example.test" not in all_xml
        shared_strings = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        shared_text = "".join(shared_strings.itertext()).replace("\r", "\n")
        for value in untrusted_values:
            assert value.replace("\r", "\n") in shared_text
        workbook_xml = ElementTree.fromstring(archive.read("xl/workbook.xml"))
        sheet_names = {
            item.attrib["name"]
            for item in workbook_xml.iter()
            if item.tag.endswith("}sheet")
        }
        assert sheet_names == {
            "BackupInfo",
            "Accounts",
            "Students",
            "Groups",
            "GroupSchedules",
            "GroupStudents",
            "Sessions",
            "SessionStudents",
            "Absences",
            "RecoveryRights",
            "Recoveries",
            "CalendarDays",
            "Policy",
            "Audit",
        }


def test_admin_export_routes_return_both_dated_files(client, engine, fixed_clock):
    seed_data(engine, fixed_clock)

    json_response = client.get("/api/exports/json")
    xlsx_response = client.get("/api/exports/xlsx")

    assert json_response.status_code == 200
    assert json_response.headers["content-type"].startswith("application/json")
    assert json_response.headers["content-disposition"].startswith(
        'attachment; filename="belen-pilates-backup-v1-'
    )
    json_payload = json_response.json()
    assert json_payload["schemaVersion"] == exports.SCHEMA_VERSION
    assert "applicationAccounts" in json_payload
    assert xlsx_response.status_code == 200
    assert xlsx_response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert xlsx_response.headers["content-disposition"].startswith(
        'attachment; filename="belen-pilates-export-'
    )
    assert ZipFile(BytesIO(xlsx_response.content)).testzip() is None


def test_export_routes_are_administrator_only(student_client):
    response = student_client.get("/api/exports/json")
    assert response.status_code == 403
