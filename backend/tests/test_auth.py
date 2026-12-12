import uuid
from datetime import datetime

import httpx
import pytest
from sqlalchemy import insert

from backend.app.phones import normalize_phone
from backend.app.services import accounts
from backend.app.services.common import DomainError
from backend.app.tables import application_accounts, students

ADMIN_AUTH_ID = "00000000-0000-4000-8000-000000000022"
ADMIN_ACCOUNT_ID = "00000000-0000-4000-8000-000000000011"


def _insert_account(engine, *, role="administrator", student_id=None, pending=True):
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id=ADMIN_ACCOUNT_ID,
                auth_user_id=ADMIN_AUTH_ID,
                student_id=student_id,
                email="admin@example.test",
                role=role,
                active=True,
                must_change_password=pending,
                created_at=datetime(2026, 11, 17, 12, 0),
            )
        )


def test_protected_api_requires_a_valid_session(unauthenticated_client):
    response = unauthenticated_client.get("/api/students")
    assert response.status_code == 401
    assert response.json()["detail"] == "Inicia sesión para continuar."


def test_invalid_account_payload_does_not_echo_initial_password(client):
    secret = "synthetic-password-that-must-not-be-echoed"
    missing_email = client.post(
        "/api/students/1/account", json={"initialPassword": secret}
    )
    assert missing_email.status_code == 422
    assert secret not in missing_email.text
    assert "input" not in missing_email.json()["detail"][0]

    oversized_secret = "x" * 257
    oversized_password = client.post(
        "/api/students/1/account",
        json={"email": "student@example.test", "initialPassword": oversized_secret},
    )
    assert oversized_password.status_code == 422
    assert oversized_secret not in oversized_password.text
    assert "input" not in oversized_password.json()["detail"][0]


def test_initial_password_gate_applies_to_direct_api_calls_and_clears_after_auth_success(
    unauthenticated_client, engine, monkeypatch
):
    _insert_account(engine)
    monkeypatch.setattr(
        accounts,
        "authenticate_token",
        lambda _token: {"auth_user_id": ADMIN_AUTH_ID, "email": "admin@example.test"},
    )
    changed_passwords: list[str] = []
    monkeypatch.setattr(
        accounts,
        "update_auth_password",
        lambda _auth_id, password: changed_passwords.append(password),
    )

    headers = {"Authorization": "Bearer synthetic-access-token"}
    pending = unauthenticated_client.get("/api/auth/session", headers=headers)
    assert pending.status_code == 200
    assert pending.json() == {
        "authenticated": True,
        "role": "administrator",
        "studentId": None,
        "mustChangePassword": True,
        "email": "admin@example.test",
    }
    assert unauthenticated_client.get("/api/groups", headers=headers).status_code == 403

    secret = "synthetic-initial-password"
    changed = unauthenticated_client.post(
        "/api/auth/change-initial-password",
        headers=headers,
        json={"password": secret},
    )
    assert changed.status_code == 200
    assert changed.json() == {"mustChangePassword": False}
    assert secret not in changed.text
    assert changed_passwords == [secret]
    assert unauthenticated_client.get("/api/groups", headers=headers).status_code == 200


def test_initial_password_gate_denies_every_business_route_by_role(
    unauthenticated_client, engine, monkeypatch
):
    _insert_account(engine)
    with engine.begin() as connection:
        result = connection.execute(
            insert(students).values(
                name="Alumna pendiente",
                normalized_name="alumna pendiente",
                phone=normalize_phone("612345678"),
                active=True,
                created_at=datetime(2026, 11, 17, 12, 0),
            )
        )
        student_id = result.inserted_primary_key[0]
        connection.execute(
            insert(application_accounts).values(
                id="00000000-0000-4000-8000-000000000033",
                auth_user_id="00000000-0000-4000-8000-000000000034",
                student_id=student_id,
                email="pending-student@example.test",
                role="student",
                active=True,
                must_change_password=True,
                created_at=datetime(2026, 11, 17, 12, 0),
            )
        )

    identities = {
        "pending-admin-token": {
            "auth_user_id": ADMIN_AUTH_ID,
            "email": "admin@example.test",
        },
        "pending-student-token": {
            "auth_user_id": "00000000-0000-4000-8000-000000000034",
            "email": "pending-student@example.test",
        },
    }
    monkeypatch.setattr(accounts, "authenticate_token", identities.__getitem__)
    group_payload = {
        "name": "Grupo de prueba",
        "level": "Inicial",
        "modality": "Reformer",
        "weekday": 1,
        "startTime": "09:00",
        "recurrence": "Semanal",
        "capacity": 4,
        "studentIds": [],
    }
    student_payload = {"name": "Nueva alumna", "phone": "612345679", "groupIds": []}
    admin_calls = [
        ("GET", "/api/students", None),
        ("POST", "/api/students", student_payload),
        ("GET", "/api/students/1", None),
        ("PUT", "/api/students/1", student_payload),
        ("DELETE", "/api/students/1", {"reason": "Prueba de baja"}),
        ("GET", "/api/students/1/sessions", None),
        (
            "POST",
            "/api/students/1/account",
            {
                "email": "new-student@example.test",
                "initialPassword": "synthetic-password",
            },
        ),
        ("GET", "/api/groups", None),
        ("POST", "/api/groups", group_payload),
        ("PUT", "/api/groups/1", group_payload),
        (
            "GET",
            "/api/sessions?start=2026-11-17&end=2026-11-17",
            None,
        ),
        ("GET", "/api/sessions/quick-absence?student_id=1", None),
        ("GET", "/api/sessions/1", None),
        ("GET", "/api/absences", None),
        ("POST", "/api/absences", {"studentId": 1, "sessionId": 1}),
        ("GET", "/api/absences/1/recoveries", None),
        ("POST", "/api/recoveries", {"absenceId": 1, "sessionId": 1}),
        ("GET", "/api/recovery-policy", None),
        (
            "PUT",
            "/api/recovery-policy",
            {"noticeHours": 24, "recoveryDays": 7, "reason": "Prueba"},
        ),
        (
            "POST",
            "/api/corrections/absences/1/revoke",
            {"reason": "Prueba"},
        ),
        (
            "POST",
            "/api/corrections/recoveries/1/move",
            {"sessionId": 2, "reason": "Prueba"},
        ),
        (
            "GET",
            "/api/calendar?start=2026-11-17&end=2026-11-17",
            None,
        ),
        (
            "PUT",
            "/api/calendar/days/2026-11-18",
            {"isNonWorking": True, "note": "Prueba"},
        ),
        (
            "POST",
            "/api/calendar/manual-sessions",
            {"groupId": 1, "startsAt": "2026-11-19T10:00:00"},
        ),
        ("GET", "/api/admin/search?q=alumna", None),
        ("GET", "/api/admin/correction-records", None),
        (
            "PUT",
            "/api/admin/students/1/profile",
            {"name": "Corregida", "phone": "612345678", "reason": "Prueba"},
        ),
        ("PUT", "/api/admin/groups/1", {**group_payload, "reason": "Prueba"}),
        ("GET", "/api/exports/json", None),
        ("GET", "/api/exports/xlsx", None),
    ]
    student_calls = [
        ("GET", "/api/portal", None),
        ("POST", "/api/portal/absences", {"sessionId": 1}),
        ("GET", "/api/portal/absences/1/recoveries", None),
        (
            "POST",
            "/api/portal/recoveries",
            {"absenceId": 1, "sessionId": 1},
        ),
    ]

    for token, calls in (
        ("pending-admin-token", admin_calls),
        ("pending-student-token", student_calls),
    ):
        headers = {"Authorization": f"Bearer {token}"}
        for method, path, body in calls:
            response = unauthenticated_client.request(
                method, path, headers=headers, json=body
            )
            assert response.status_code == 403, (
                f"{method} {path} permitió el acceso antes del cambio inicial: "
                f"{response.status_code} {response.text}"
            )


def test_student_role_cannot_use_administrator_routes(
    unauthenticated_client, engine, monkeypatch
):
    with engine.begin() as connection:
        result = connection.execute(
            insert(students).values(
                name="Alumna de prueba",
                normalized_name="alumna de prueba",
                phone=normalize_phone("612345678"),
                active=True,
                created_at=datetime(2026, 11, 17, 12, 0),
            )
        )
        student_id = result.inserted_primary_key[0]
    _insert_account(engine, role="student", student_id=student_id, pending=False)
    monkeypatch.setattr(
        accounts,
        "authenticate_token",
        lambda _token: {"auth_user_id": ADMIN_AUTH_ID, "email": "admin@example.test"},
    )

    response = unauthenticated_client.get(
        "/api/groups", headers={"Authorization": "Bearer student-token"}
    )
    assert response.status_code == 403


def test_supabase_auth_validation_fails_closed_on_remote_failure(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "public-test-key")

    class Failure:
        status_code = 503

    monkeypatch.setattr(accounts.httpx, "get", lambda *_args, **_kwargs: Failure())
    try:
        accounts.authenticate_token("synthetic-token")
    except DomainError as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("La indisponibilidad de Auth debe cerrar el acceso.")


def test_administrator_can_create_a_linked_student_account_without_returning_password(
    client, engine, monkeypatch
):
    from backend.app.services.students import create_student

    student = create_student(
        engine,
        {"name": "Alumna con cuenta", "phone": "612345678", "groupIds": []},
    )
    initial_password = "synthetic-private-password"
    created_auth: list[tuple[str, str]] = []
    monkeypatch.setattr(
        accounts,
        "create_auth_user",
        lambda email, password: (
            created_auth.append((email, password))
            or {"auth_user_id": "00000000-0000-4000-8000-000000000033", "email": email}
        ),
    )

    response = client.post(
        f"/api/students/{student['id']}/account",
        json={"email": " Alumna@Example.Test ", "initialPassword": initial_password},
    )
    assert response.status_code == 201
    assert response.json()["studentId"] == student["id"]
    assert response.json()["email"] == "alumna@example.test"
    assert initial_password not in response.text
    assert created_auth == [("alumna@example.test", initial_password)]
    with engine.connect() as connection:
        row = (
            connection.execute(
                application_accounts.select().where(
                    application_accounts.c.student_id == student["id"]
                )
            )
            .mappings()
            .one()
        )
    assert row["role"] == "student"
    assert row["active"] is True
    assert row["must_change_password"] is True


def test_duplicate_account_email_returns_conflict_and_cleans_up_new_auth_user(
    client, monkeypatch
):
    first_student = client.post(
        "/api/students",
        json={"name": "Primera alumna", "phone": "612345671", "groupIds": []},
    ).json()
    second_student = client.post(
        "/api/students",
        json={"name": "Segunda alumna", "phone": "612345672", "groupIds": []},
    ).json()
    created_auth_ids = iter(
        (
            "00000000-0000-4000-8000-000000000081",
            "00000000-0000-4000-8000-000000000082",
        )
    )
    deleted_auth_ids = []
    monkeypatch.setattr(
        accounts,
        "create_auth_user",
        lambda email, _password: {
            "auth_user_id": next(created_auth_ids),
            "email": email,
        },
    )
    monkeypatch.setattr(accounts, "delete_auth_user", deleted_auth_ids.append)

    first = client.post(
        f"/api/students/{first_student['id']}/account",
        json={"email": "shared@example.test", "initialPassword": "first-password"},
    )
    duplicate = client.post(
        f"/api/students/{second_student['id']}/account",
        json={"email": "shared@example.test", "initialPassword": "second-password"},
    )

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert deleted_auth_ids == ["00000000-0000-4000-8000-000000000082"]


def test_inactive_account_cannot_use_an_old_supabase_session(
    unauthenticated_client, engine, monkeypatch
):
    _insert_account(engine, pending=False)
    with engine.begin() as connection:
        connection.execute(
            application_accounts.update()
            .where(application_accounts.c.id == ADMIN_ACCOUNT_ID)
            .values(active=False)
        )
    monkeypatch.setattr(
        accounts,
        "authenticate_token",
        lambda _token: {"auth_user_id": ADMIN_AUTH_ID, "email": "admin@example.test"},
    )

    response = unauthenticated_client.get(
        "/api/auth/session", headers={"Authorization": "Bearer old-token"}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "La cuenta está desactivada."


def test_student_phone_is_normalized_to_default_spanish_region():
    assert normalize_phone("612 345 678") == "+34612345678"
    assert normalize_phone("+1 (202) 555-0101") == "+12025550101"


def test_auth_token_handles_invalid_configuration_remote_errors_and_payloads(
    monkeypatch,
):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    with pytest.raises(Exception) as missing:
        accounts.authenticate_token("token")
    assert getattr(missing.value, "status_code", None) == 503

    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example.test/")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "public-test-key")

    def network_error(*_args, **_kwargs):
        raise httpx.ConnectError("synthetic network failure")

    monkeypatch.setattr(accounts.httpx, "get", network_error)
    with pytest.raises(Exception) as unavailable:
        accounts.authenticate_token("token")
    assert getattr(unavailable.value, "status_code", None) == 503

    class Response:
        def __init__(self, status_code, payload=None):
            self.status_code = status_code
            self.payload = payload

        def json(self):
            return self.payload

    for status, expected in ((401, 401), (503, 503), (403, 401)):
        monkeypatch.setattr(
            accounts.httpx, "get", lambda *_a, _s=status, **_k: Response(_s)
        )
        with pytest.raises(Exception) as rejected:
            accounts.authenticate_token("token")
        assert getattr(rejected.value, "status_code", None) == expected

    monkeypatch.setattr(
        accounts.httpx,
        "get",
        lambda *_a, **_k: Response(200, {"id": "invalid-uuid", "email": "x@test"}),
    )
    with pytest.raises(Exception) as malformed:
        accounts.authenticate_token("token")
    assert getattr(malformed.value, "status_code", None) == 401

    user_id = "00000000-0000-4000-8000-000000000074"
    monkeypatch.setattr(
        accounts.httpx,
        "get",
        lambda *_a, **_k: Response(
            200, {"id": user_id, "email": " ADMIN@EXAMPLE.TEST "}
        ),
    )
    assert accounts.authenticate_token("token") == {
        "auth_user_id": str(uuid.UUID(user_id)),
        "email": "admin@example.test",
    }


def test_auth_admin_http_helpers_use_secret_only_and_fail_closed(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "public-test-key")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "synthetic-server-secret")

    class Response:
        status_code = 201

        def json(self):
            return {
                "id": "00000000-0000-4000-8000-000000000075",
                "email": "student@example.test",
            }

    calls = []

    def request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return Response()

    monkeypatch.setattr(
        accounts.httpx, "post", lambda url, **kwargs: request("POST", url, **kwargs)
    )
    user = accounts.create_auth_user("student@example.test", "synthetic-password")
    assert user["email"] == "student@example.test"
    assert calls[0][2]["headers"]["apikey"] == "synthetic-server-secret"
    assert calls[0][2]["json"]["password"] == "synthetic-password"

    monkeypatch.setattr(
        accounts.httpx, "put", lambda url, **kwargs: request("PUT", url, **kwargs)
    )
    accounts.update_auth_password(user["auth_user_id"], "new-synthetic-password")
    assert calls[-1][2]["json"] == {"password": "new-synthetic-password"}

    monkeypatch.setattr(
        accounts.httpx,
        "delete",
        lambda url, **kwargs: request("DELETE", url, **kwargs),
    )
    accounts.delete_auth_user(user["auth_user_id"])
    assert calls[-1][0] == "DELETE"

    class Rejected:
        status_code = 422

    monkeypatch.setattr(accounts.httpx, "delete", lambda *_a, **_k: Rejected())
    with pytest.raises(DomainError) as failed_delete:
        accounts.delete_auth_user(user["auth_user_id"])
    assert failed_delete.value.status_code == 502

    class Missing:
        status_code = 404

    monkeypatch.setattr(accounts.httpx, "delete", lambda *_a, **_k: Missing())
    accounts.delete_auth_user(user["auth_user_id"])

    def failed_request(*_args, **_kwargs):
        raise httpx.ConnectError("network unavailable")

    monkeypatch.setattr(accounts.httpx, "delete", failed_request)
    with pytest.raises(DomainError) as unreachable_delete:
        accounts.delete_auth_user(user["auth_user_id"])
    assert unreachable_delete.value.status_code == 503

    monkeypatch.setattr(accounts.httpx, "put", lambda *_a, **_k: Rejected())
    with pytest.raises(Exception) as failed_update:
        accounts.update_auth_password(user["auth_user_id"], "password")
    assert getattr(failed_update.value, "status_code", None) == 502

    monkeypatch.delenv("SUPABASE_SECRET_KEY")
    with pytest.raises(DomainError) as missing_delete_secret:
        accounts.delete_auth_user(user["auth_user_id"])
    assert missing_delete_secret.value.status_code == 503
    accounts.ban_auth_user(user["auth_user_id"])


def test_student_account_validation_and_remote_creation_failure_cleanup(
    engine, monkeypatch
):
    with pytest.raises(Exception) as invalid_email:
        accounts.create_student_account(engine, 1, "not-an-email", "password")
    assert getattr(invalid_email.value, "status_code", None) == 422
    with pytest.raises(Exception) as empty_password:
        accounts.create_student_account(engine, 1, "student@example.test", "  ")
    assert getattr(empty_password.value, "status_code", None) == 422

    deleted = []
    monkeypatch.setattr(
        accounts,
        "create_auth_user",
        lambda *_args: {
            "auth_user_id": "00000000-0000-4000-8000-000000000076",
            "email": "student@example.test",
        },
    )
    monkeypatch.setattr(accounts, "delete_auth_user", deleted.append)
    with pytest.raises(DomainError) as unavailable_student:
        accounts.create_student_account(
            engine, 99999, "student@example.test", "password"
        )
    assert unavailable_student.value.status_code == 404
    assert deleted == ["00000000-0000-4000-8000-000000000076"]

    def failed_cleanup(_auth_user_id):
        raise DomainError("No se pudo limpiar la cuenta Auth.", 502)

    monkeypatch.setattr(accounts, "delete_auth_user", failed_cleanup)
    with pytest.raises(DomainError) as cleanup_failure:
        accounts.create_student_account(
            engine, 99999, "student@example.test", "password"
        )
    assert cleanup_failure.value.status_code == 502
