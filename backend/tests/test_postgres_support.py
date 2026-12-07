import pytest

pytest_plugins = ("backend.tests.postgres_support",)


def test_postgres_test_url_accepts_loopback_test_database() -> None:
    from backend.tests.postgres_support import validate_test_database_url

    url = validate_test_database_url(
        "postgresql://test_admin:test_password@127.0.0.1:5432/pilates_test"
    )

    assert url.drivername == "postgresql+psycopg"
    assert url.database == "pilates_test"


@pytest.mark.parametrize(
    "value",
    [
        "postgresql://user:password@db.example.com:5432/pilates_test",
        "postgresql://user:password@127.0.0.1:5432/pilates",
        "sqlite:///./test.db",
    ],
)
def test_postgres_test_url_rejects_non_disposable_targets(value: str) -> None:
    from backend.tests.postgres_support import validate_test_database_url

    with pytest.raises(ValueError):
        validate_test_database_url(value)


def test_role_url_replaces_credentials_without_changing_test_target() -> None:
    from sqlalchemy.engine import make_url

    from backend.tests.postgres_support import role_url, validate_test_database_url

    base = validate_test_database_url(
        "postgresql://test_admin:admin_password@localhost:5432/pilates_test"
    )

    app_url = make_url(role_url(base, "pilates_app", "ephemeral_password"))

    assert app_url.username == "pilates_app"
    assert app_url.password == "ephemeral_password"
    assert app_url.host == "localhost"
    assert app_url.database == "pilates_test"
