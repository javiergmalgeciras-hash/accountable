from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert

from backend.app.auth import require_administrator, session_actor
from backend.app.database import get_engine, make_engine, upgrade_database
from backend.app.db_context import Actor
from backend.app.main import app
from backend.app.tables import application_accounts

FIXED_NOW = datetime(2026, 11, 17, 12, 0)
TEST_ADMIN = Actor(
    account_id="00000000-0000-4000-8000-000000000001",
    auth_user_id="00000000-0000-4000-8000-000000000002",
    role="administrator",
    student_id=None,
    email="admin@example.test",
    active=True,
    must_change_password=False,
)
TEST_STUDENT = Actor(
    account_id="00000000-0000-4000-8000-000000000003",
    auth_user_id="00000000-0000-4000-8000-000000000004",
    role="student",
    student_id=1,
    email="student@example.test",
    active=True,
    must_change_password=False,
)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> datetime:
    monkeypatch.setenv("PILATES_TEST_NOW", FIXED_NOW.isoformat())
    return FIXED_NOW


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    return f"sqlite:///{(tmp_path / 'test.sqlite').as_posix()}"


@pytest.fixture
def engine(db_url: str):
    upgrade_database(db_url)
    database = make_engine(db_url)
    yield database
    database.dispose()


@pytest.fixture
def client(engine, db_url: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PILATES_DATABASE_URL", db_url)
    monkeypatch.setenv("DATABASE_URL", db_url)
    app.dependency_overrides[get_engine] = lambda: engine
    app.dependency_overrides[require_administrator] = lambda: TEST_ADMIN
    with engine.begin() as connection:
        connection.execute(
            insert(application_accounts).values(
                id=TEST_ADMIN.account_id,
                auth_user_id=TEST_ADMIN.auth_user_id,
                student_id=None,
                email=TEST_ADMIN.email,
                role=TEST_ADMIN.role,
                active=True,
                must_change_password=False,
                created_at=FIXED_NOW,
            )
        )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def unauthenticated_client(engine, db_url: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PILATES_DATABASE_URL", db_url)
    monkeypatch.setenv("DATABASE_URL", db_url)
    app.dependency_overrides[get_engine] = lambda: engine
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def student_client(engine, db_url: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PILATES_DATABASE_URL", db_url)
    monkeypatch.setenv("DATABASE_URL", db_url)
    app.dependency_overrides[get_engine] = lambda: engine
    app.dependency_overrides[session_actor] = lambda: TEST_STUDENT
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
