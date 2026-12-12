import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.routers.e2e_auth import _TEST_USERS, router
from backend.app.seed import seed_data
from backend.app.services import accounts
from backend.app.services.common import DomainError
from backend.app.synthetic_auth import validate_synthetic_auth_environment

auth_test_app = FastAPI()
auth_test_app.include_router(router)


@pytest.fixture
def test_auth_client(monkeypatch):
    monkeypatch.delenv("PILATES_LOCAL_AUTH", raising=False)
    monkeypatch.setenv("PILATES_E2E_AUTH", "1")
    monkeypatch.delenv("PILATES_ENV", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    with TestClient(auth_test_app) as client:
        yield client


def test_e2e_auth_mode_uses_only_synthetic_auth_values(test_auth_client, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    assert accounts.public_auth_config() == {
        "url": "http://127.0.0.1:8001",
        "publishableKey": "e2e-public",
    }
    assert accounts.authenticate_token("e2e-admin-token") == {
        "auth_user_id": "00000000-0000-4000-8000-000000000101",
        "email": "admin@example.test",
    }
    with pytest.raises(DomainError, match="sesi"):
        accounts.authenticate_token("unrecognized-test-token")

    email = "new-student@example.test"
    created = accounts.create_auth_user(email, "initial-test-password")
    token = _TEST_USERS[email][1]
    assert accounts.authenticate_token(token) == created
    accounts.update_auth_password(created["auth_user_id"], "new-test-password")
    assert _TEST_USERS[email][0] == "new-test-password"
    refreshed_token = _TEST_USERS[email][1]
    assert refreshed_token != token
    with pytest.raises(DomainError, match="sesi"):
        accounts.authenticate_token(token)
    assert accounts.authenticate_token(refreshed_token) == created

    refresh_response = test_auth_client.post(
        "/auth/v1/token?grant_type=refresh_token",
        json={"refresh_token": f"refresh-{token}"},
    )
    assert refresh_response.status_code == 200
    assert refresh_response.json()["access_token"] == refreshed_token

    accounts.delete_auth_user(created["auth_user_id"])
    with pytest.raises(DomainError, match="sesi"):
        accounts.authenticate_token(refreshed_token)
    accounts.ban_auth_user("synthetic-id")
    accounts.sign_out_token("e2e-admin-token")
    monkeypatch.delenv("PILATES_E2E_AUTH")
    with pytest.raises(DomainError, match="no está configurada"):
        accounts.public_auth_config()


def test_e2e_auth_endpoint_issues_and_refreshes_synthetic_sessions(test_auth_client):
    response = test_auth_client.post(
        "/auth/v1/token?grant_type=password",
        json={"email": "admin@example.test", "password": "admin-test-password"},
    )
    assert response.status_code == 200
    assert response.json()["access_token"] == "e2e-admin-token"
    assert response.json()["user"]["id"] == "00000000-0000-4000-8000-000000000101"
    assert response.json()["user"]["email"] == "admin@example.test"

    refreshed = test_auth_client.post(
        "/auth/v1/token?grant_type=refresh_token",
        json={"refresh_token": "refresh-e2e-admin-token"},
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"] == "e2e-admin-token"
    assert refreshed.json()["user"]["id"] == "00000000-0000-4000-8000-000000000101"

    assert (
        test_auth_client.post(
            "/auth/v1/logout", headers={"Authorization": "Bearer e2e-admin-token"}
        ).status_code
        == 204
    )


def test_e2e_auth_endpoint_rejects_bad_credentials_and_grants(test_auth_client):
    wrong_password = test_auth_client.post(
        "/auth/v1/token?grant_type=password",
        json={"email": "admin@example.test", "password": "incorrect"},
    )
    assert wrong_password.status_code == 400

    invalid_refresh = test_auth_client.post(
        "/auth/v1/token?grant_type=refresh_token",
        json={"refresh_token": "invalid"},
    )
    assert invalid_refresh.status_code == 400

    unsupported = test_auth_client.post(
        "/auth/v1/token?grant_type=magic", json={"email": "admin@example.test"}
    )
    assert unsupported.status_code == 400


def test_e2e_auth_endpoint_is_unavailable_outside_test_mode(
    test_auth_client, monkeypatch
):
    monkeypatch.delenv("PILATES_E2E_AUTH")
    response = test_auth_client.post(
        "/auth/v1/token?grant_type=password",
        json={"email": "admin@example.test", "password": "admin-test-password"},
    )
    assert response.status_code == 404


def test_local_auth_mode_uses_only_synthetic_auth_values(
    test_auth_client, monkeypatch, engine, fixed_clock
):
    monkeypatch.delenv("PILATES_E2E_AUTH")
    monkeypatch.setenv("PILATES_LOCAL_AUTH", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")

    assert accounts.public_auth_config() == {
        "url": "http://127.0.0.1:8000",
        "publishableKey": "local-public",
    }
    assert accounts.authenticate_token("e2e-admin-token") == {
        "auth_user_id": "00000000-0000-4000-8000-000000000101",
        "email": "admin@example.test",
    }
    seed_data(engine, fixed_clock, seed_accounts=True)
    actor = accounts.load_actor(engine, "00000000-0000-4000-8000-000000000101")
    assert actor is not None
    assert actor.role == "administrator"
    assert actor.email == "admin@example.test"
    response = test_auth_client.post(
        "/auth/v1/token?grant_type=password",
        json={"email": "admin@example.test", "password": "admin-test-password"},
    )
    assert response.status_code == 200
    assert response.json()["access_token"] == "e2e-admin-token"


def test_synthetic_auth_is_unavailable_in_production(test_auth_client, monkeypatch):
    monkeypatch.delenv("PILATES_E2E_AUTH")
    monkeypatch.setenv("PILATES_LOCAL_AUTH", "1")
    monkeypatch.setenv("PILATES_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)

    response = test_auth_client.post(
        "/auth/v1/token?grant_type=password",
        json={"email": "admin@example.test", "password": "admin-test-password"},
    )

    assert response.status_code == 404
    with pytest.raises(DomainError, match="no está configurada"):
        accounts.public_auth_config()


@pytest.mark.parametrize(
    ("database_url", "production_marker", "production_value"),
    [
        ("postgresql+psycopg://app@localhost/pilates", None, None),
        ("sqlite:///:memory:", "PILATES_ENV", "production"),
        ("sqlite:///:memory:", "RENDER", "true"),
        ("sqlite:///:memory:", "RENDER_SERVICE_ID", "srv-test"),
    ],
)
def test_synthetic_auth_configuration_fails_closed(
    monkeypatch, database_url, production_marker, production_value
):
    monkeypatch.setenv("PILATES_LOCAL_AUTH", "1")
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.delenv("PILATES_E2E_AUTH", raising=False)
    monkeypatch.delenv("PILATES_ENV", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    if production_marker:
        monkeypatch.setenv(production_marker, production_value)

    with pytest.raises(RuntimeError, match="autenticación sintética"):
        validate_synthetic_auth_environment()
