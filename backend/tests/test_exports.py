import importlib.util
import json
from datetime import UTC, datetime
from io import BytesIO
from zipfile import ZipFile

import pytest
from sqlalchemy import insert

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


@pytest.mark.skipif(
    importlib.util.find_spec("xlsxwriter") is None,
    reason="XlsxWriter no está disponible en este entorno.",
)
def test_xlsx_export_writes_untrusted_text_as_plain_cells(client, engine, fixed_clock):
    seed_data(engine, fixed_clock)
    with engine.begin() as connection:
        connection.execute(
            insert(students).values(
                name="=1+1 +34600000000 https://example.test",
                normalized_name="=1+1 +34600000000 https://example.test",
                phone="+34600000998",
                active=True,
                created_at=fixed_clock,
            )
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
        shared_strings = archive.read("xl/sharedStrings.xml").decode("utf-8")
        assert "=1+1 +34600000000 https://example.test" in shared_strings


def test_export_routes_are_administrator_only(student_client):
    response = student_client.get("/api/exports/json")
    assert response.status_code == 403
