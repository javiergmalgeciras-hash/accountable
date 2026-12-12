import os
import time
from pathlib import Path
from threading import Lock

from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url

from alembic import command

_engine: Engine | None = None
_engine_url: str | None = None
_migration_lock = Lock()
_ROOT = Path(__file__).resolve().parents[2]
_ADVISORY_LOCK_KEY = 1_938_601_207
_MIGRATION_LOCK_TIMEOUT = 30


def _normalize_postgres_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def database_url() -> str:
    url = os.environ.get("DATABASE_URL") or os.environ.get(
        "PILATES_DATABASE_URL", "sqlite:///./data/pilates.db"
    )
    normalized = _normalize_postgres_url(url)
    if not normalized.startswith(("sqlite:", "postgresql+psycopg://")):
        raise ValueError("DATABASE_URL debe apuntar a SQLite o PostgreSQL.")
    return normalized


def make_engine(url: str) -> Engine:
    normalized = _normalize_postgres_url(url)
    if normalized.startswith("sqlite:"):
        engine = create_engine(
            normalized, connect_args={"check_same_thread": False, "timeout": 30}
        )

        @event.listens_for(engine, "connect")
        def enable_sqlite_constraints(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()

        return engine

    if normalized.startswith("postgresql+psycopg://"):
        engine = create_engine(
            normalized, pool_pre_ping=True, pool_size=5, max_overflow=5
        )

        @event.listens_for(engine, "begin")
        def set_transaction_identity(connection) -> None:
            from backend.app.db_context import (
                current_auth_subject,
                current_transaction_settings,
            )

            subject = current_auth_subject()
            if subject is None:
                raise RuntimeError(
                    "La consulta PostgreSQL requiere contexto autenticado."
                )
            if current_transaction_settings().read_only:
                connection.exec_driver_sql(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                )
            connection.exec_driver_sql("SET LOCAL ROLE authenticated")
            connection.exec_driver_sql("SET LOCAL TIME ZONE 'Europe/Madrid'")
            connection.execute(
                text("SELECT set_config('request.jwt.claims', :claims, true)"),
                {"claims": subject.claims_json},
            )
            connection.execute(
                text("SELECT set_config('pilates.server_request', '1', true)")
            )

        return engine

    raise ValueError("La URL de base de datos no usa un dialecto admitido.")


def make_migration_engine() -> Engine:
    """Create the operator connection without runtime role switching."""
    url = os.environ.get("MIGRATION_DATABASE_URL", "")
    if not url:
        raise ValueError("MIGRATION_DATABASE_URL es obligatoria para restaurar.")
    normalized = _normalize_postgres_url(url)
    if not normalized.startswith("postgresql+psycopg://"):
        raise ValueError("MIGRATION_DATABASE_URL debe apuntar a PostgreSQL.")
    return create_engine(normalized, pool_pre_ping=True)


def get_engine() -> Engine:
    global _engine, _engine_url
    url = database_url()
    if _engine is None or _engine_url != url:
        if _engine is not None:
            _engine.dispose()
        _engine = make_engine(url)
        _engine_url = url
    return _engine


def _alembic_config(url: str) -> Config:
    config = Config(str(_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


def _upgrade_postgres(migration_url: str) -> None:
    engine = create_engine(_normalize_postgres_url(migration_url), pool_pre_ping=True)
    deadline = time.monotonic() + _MIGRATION_LOCK_TIMEOUT
    try:
        with engine.connect() as connection:
            while not connection.execute(
                text("SELECT pg_try_advisory_lock(:lock_key)"),
                {"lock_key": _ADVISORY_LOCK_KEY},
            ).scalar_one():
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        "Se agotó el tiempo de espera del lock de migración."
                    )
                time.sleep(0.1)
            connection.commit()
            config = _alembic_config(str(connection.engine.url))
            config.attributes["connection"] = connection
            try:
                command.upgrade(config, "head")
            finally:
                if connection.in_transaction():
                    connection.commit()
                connection.execute(
                    text("SELECT pg_advisory_unlock(:lock_key)"),
                    {"lock_key": _ADVISORY_LOCK_KEY},
                )
                connection.commit()
    finally:
        engine.dispose()


def upgrade_database(url: str | None = None) -> None:
    chosen_url = _normalize_postgres_url(url or database_url())
    if chosen_url.startswith("postgresql+psycopg://"):
        migration_url = os.environ.get("MIGRATION_DATABASE_URL")
        if not migration_url and url is None:
            raise ValueError("MIGRATION_DATABASE_URL es obligatoria para PostgreSQL.")
        with _migration_lock:
            _upgrade_postgres(migration_url or chosen_url)
        return

    if not chosen_url.startswith("sqlite:"):
        raise ValueError("La base de datos debe ser SQLite o PostgreSQL.")
    sqlite_database = make_url(chosen_url).database
    if not sqlite_database or sqlite_database == ":memory:":
        database_path = None
    else:
        database_path = Path(sqlite_database)
        if not database_path.is_absolute():
            database_path = (_ROOT / database_path).resolve()
        database_path.parent.mkdir(parents=True, exist_ok=True)
    if database_path is not None and database_path.exists():
        from backend.app.preflight import check_local_sqlite

        issues = check_local_sqlite(database_path)
        if issues:
            details = []
            for issue in issues:
                if "studentId" in issue:
                    details.append(f"alumno {issue['studentId']}: {issue['kind']}")
                else:
                    details.append(
                        "historial previo a multi-user incompatible: "
                        f"{issue['acceptedAbsences']} ausencias aceptadas, "
                        f"{issue['recoveries']} reservas"
                    )
            detail = "; ".join(details)
            raise ValueError(
                "La actualización SQLite se detuvo antes de DDL. Corrige los datos "
                f"desde la fuente del centro: {detail}"
            )
    config = _alembic_config(chosen_url)
    with _migration_lock:
        command.upgrade(config, "head")
