from datetime import datetime

from alembic.config import Config
from sqlalchemy import inspect, select, text

from alembic import command
from backend.app.database import make_engine
from backend.app.seed import empty_data, run_operation, seed_data
from backend.app.tables import (
    absences,
    group_students,
    groups,
    recoveries,
    session_students,
    sessions,
    students,
)


def test_initial_migration_creates_domain_tables(engine):
    names = set(inspect(engine).get_table_names())
    assert {
        "students",
        "groups",
        "group_students",
        "sessions",
        "session_students",
        "absences",
        "recoveries",
        "calendar_days",
    } <= names
    session_columns = {
        column["name"] for column in inspect(engine).get_columns("sessions")
    }
    assert {"level", "modality"} <= session_columns


def test_session_compatibility_migration_backfills_existing_sessions(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'migration.sqlite').as_posix()}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(config, "0003_group_session_durations")

    old_engine = make_engine(db_url)
    with old_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO groups (id, name, level, modality, weekday, start_time, recurrence, capacity, active) "
                "VALUES (1, 'Grupo existente', 'Intermedio', 'Suelo', 2, '09:00', 'Semanal', 8, 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO students (id, name, normalized_name, phone, active, created_at) VALUES "
                "(1, 'Alumna origen', 'alumna origen', '600000001', 1, '2026-11-17 12:00:00'), "
                "(2, 'Alumna destino', 'alumna destino', '600000002', 1, '2026-11-17 12:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO group_students (group_id, student_id) VALUES (1, 1), (1, 2)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO sessions (id, group_id, starts_at, duration_minutes, capacity, enabled, manual) "
                "VALUES (1, 1, '2026-11-19 09:00:00', 60, 8, 1, 0), "
                "(2, 1, '2026-11-20 09:00:00', 75, 8, 1, 0)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO session_students (session_id, student_id) VALUES (1, 1), (1, 2), (2, 2)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO absences (id, student_id, session_id, registered_at, status) "
                "VALUES (1, 1, 1, '2026-11-18 09:00:00', 'accepted')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO recoveries (id, absence_id, session_id, confirmed_at, status) "
                "VALUES (1, 1, 2, '2026-11-18 10:00:00', 'confirmed')"
            )
        )
    old_engine.dispose()

    command.upgrade(config, "head")
    upgraded_engine = make_engine(db_url)
    try:
        with upgraded_engine.connect() as conn:
            session_rows = conn.execute(
                select(
                    sessions.c.id,
                    sessions.c.group_id,
                    sessions.c.starts_at,
                    sessions.c.duration_minutes,
                    sessions.c.level,
                    sessions.c.modality,
                ).order_by(sessions.c.id)
            ).all()
            group_student_rows = conn.execute(
                select(group_students.c.group_id, group_students.c.student_id).order_by(
                    group_students.c.student_id
                )
            ).all()
            session_student_rows = conn.execute(
                select(
                    session_students.c.session_id, session_students.c.student_id
                ).order_by(session_students.c.session_id, session_students.c.student_id)
            ).all()
            absence_rows = conn.execute(
                select(
                    absences.c.id,
                    absences.c.student_id,
                    absences.c.session_id,
                    absences.c.registered_at,
                    absences.c.status,
                )
            ).all()
            recovery_rows = conn.execute(
                select(
                    recoveries.c.id,
                    recoveries.c.absence_id,
                    recoveries.c.session_id,
                    recoveries.c.confirmed_at,
                    recoveries.c.status,
                )
            ).all()
            foreign_key_violations = conn.exec_driver_sql(
                "PRAGMA foreign_key_check"
            ).all()

        assert session_rows == [
            (1, 1, datetime(2026, 11, 19, 9, 0), 60, "Intermedio", "Suelo"),
            (2, 1, datetime(2026, 11, 20, 9, 0), 75, "Intermedio", "Suelo"),
        ]
        assert group_student_rows == [(1, 1), (1, 2)]
        assert session_student_rows == [(1, 1), (1, 2), (2, 2)]
        assert absence_rows == [(1, 1, 1, datetime(2026, 11, 18, 9, 0), "accepted")]
        assert recovery_rows == [(1, 1, 2, datetime(2026, 11, 18, 10, 0), "confirmed")]
        assert foreign_key_violations == []
    finally:
        upgraded_engine.dispose()


def test_seed_contains_only_fictitious_pilates_data_and_empty_removes_it(engine):
    seed_data(engine, datetime(2026, 11, 17, 12, 0))
    with engine.connect() as conn:
        student_rows = conn.execute(select(students.c.name, students.c.phone)).all()
        group_names = conn.execute(select(groups.c.name)).scalars().all()
        recovery_count = conn.execute(select(recoveries.c.id)).all()
        session_rows = conn.execute(select(sessions.c.starts_at)).all()
        absence_statuses = conn.execute(select(absences.c.status)).scalars().all()
    assert len(student_rows) >= 50
    assert all(name.startswith("Alumna de prueba") for name, _ in student_rows)
    assert all(phone and phone.startswith("+34") for _, phone in student_rows)
    assert "Reformer mañana" in group_names
    assert recovery_count
    assert "accepted" in absence_statuses
    assert "rejected" in absence_statuses
    assert any(
        (row.starts_at - datetime(2026, 11, 17, 12, 0)).total_seconds() < 24 * 60 * 60
        for row in session_rows
        if row.starts_at >= datetime(2026, 11, 17, 12, 0)
    )
    empty_data(engine)
    with engine.connect() as conn:
        assert conn.execute(select(students.c.id)).all() == []


def test_seed_and_empty_commands_require_explicit_yes(engine):
    seed_data(engine, datetime(2026, 11, 17, 12, 0))
    with engine.connect() as conn:
        before = len(conn.execute(select(students.c.id)).all())
    assert run_operation(engine, empty=True, input_fn=lambda _: "no") is False
    with engine.connect() as conn:
        assert len(conn.execute(select(students.c.id)).all()) == before
    assert run_operation(engine, empty=True, input_fn=lambda _: "yes") is True
    with engine.connect() as conn:
        assert conn.execute(select(students.c.id)).all() == []


def test_shared_database_url_selects_postgresql_driver(engine, monkeypatch):
    from backend.app.database import database_url

    monkeypatch.setenv("DATABASE_URL", "postgresql://db.example.test/pilates")
    monkeypatch.setenv("PILATES_DATABASE_URL", "sqlite:///./ignored-local.sqlite")
    monkeypatch.setenv("SUPABASE_URL", "https://not-used.example")
    assert database_url().startswith("postgresql+psycopg://")
