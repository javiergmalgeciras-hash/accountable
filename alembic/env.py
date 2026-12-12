from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context
from backend.app.preflight import check_local_sqlite
from backend.app.tables import metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        context.configure(
            connection=supplied_connection,
            target_metadata=target_metadata,
            render_as_batch=supplied_connection.dialect.name == "sqlite",
        )
        with context.begin_transaction():
            if supplied_connection.dialect.name == "postgresql":
                current_revision = context.get_context().get_current_revision()
                if current_revision in {
                    None,
                    "0001_initial",
                    "0002_group_weekly_schedules",
                    "0003_group_session_durations",
                    "0004_session_tags",
                }:
                    # Revision 0005 contains historical SQL bodies that refer
                    # to auth.uid(). Defer their body validation only until
                    # revision 0007 replaces them inside this same transaction.
                    supplied_connection.exec_driver_sql(
                        "SET LOCAL check_function_bodies = off"
                    )
            context.run_migrations()
        return

    database_url = config.get_main_option("sqlalchemy.url")
    sqlite = database_url.startswith("sqlite:")
    connect_args = {"check_same_thread": False} if sqlite else {}
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )
    with connectable.connect() as connection:
        if sqlite:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
            database_path = connection.exec_driver_sql(
                "PRAGMA database_list"
            ).one()[2]
            if database_path and check_local_sqlite(Path(database_path)):
                raise RuntimeError(
                    "La migración SQLite se detuvo antes de DDL por datos "
                    "incompatibles. Ejecuta scripts/preflight_local_sqlite.py."
                )
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=sqlite,
        )
        try:
            with context.begin_transaction():
                context.run_migrations()
            if sqlite:
                violations = connection.exec_driver_sql(
                    "PRAGMA foreign_key_check"
                ).all()
                if violations:
                    raise RuntimeError(
                        "La migración SQLite dejó referencias inválidas."
                    )
        finally:
            if sqlite:
                if connection.in_transaction():
                    connection.commit()
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
