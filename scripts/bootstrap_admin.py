"""Link an existing Supabase Auth user to the first application administrator."""

from __future__ import annotations

import getpass
import os
import sys
import uuid

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Connection, make_url
from sqlalchemy.exc import SQLAlchemyError

_MIGRATOR_ROLE = "pilates_migrator"
_REQUIRED_REVISION = "0008_alembic_version_rls"


class BootstrapError(RuntimeError):
    """A safe-to-display preflight or input validation error."""


def _migration_url(value: str) -> URL:
    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise BootstrapError("MIGRATION_DATABASE_URL debe usar PostgreSQL con psycopg.")
    return url


def _read_identity() -> tuple[str, str]:
    try:
        auth_user_id = str(
            uuid.UUID(
                getpass.getpass("UUID Auth verificado (entrada oculta): ").strip()
            )
        )
    except ValueError as exc:
        raise BootstrapError("El UUID Auth no es válido.") from exc

    email = getpass.getpass("Correo Auth verificado (entrada oculta): ").strip().lower()
    if not email or "@" not in email:
        raise BootstrapError("El correo Auth no es válido.")
    return auth_user_id, email


def _validate_connection(connection: Connection) -> None:
    current_user = connection.execute(text("SELECT current_user")).scalar_one()
    if current_user != _MIGRATOR_ROLE:
        raise BootstrapError("La conexión no corresponde a pilates_migrator.")

    revision = connection.execute(
        text("SELECT version_num FROM public.alembic_version")
    ).scalar_one_or_none()
    if revision != _REQUIRED_REVISION:
        raise BootstrapError("La base no está en la revisión 0008 requerida.")

    table_owner = connection.execute(
        text(
            """
            SELECT pg_get_userbyid(relowner)
            FROM pg_class
            WHERE oid = 'public.application_accounts'::regclass
            """
        )
    ).scalar_one()
    if table_owner != current_user:
        raise BootstrapError(
            "pilates_migrator no es propietario de application_accounts."
        )

    auth_schema_usage = connection.execute(
        text("SELECT has_schema_privilege(current_user, 'auth', 'USAGE')")
    ).scalar_one()
    if auth_schema_usage:
        raise BootstrapError("La conexión tiene acceso inesperado al esquema auth.")

    can_insert = connection.execute(
        text(
            """
            SELECT has_table_privilege(
                current_user, 'public.application_accounts', 'INSERT'
            )
            """
        )
    ).scalar_one()
    if not can_insert:
        raise BootstrapError(
            "pilates_migrator no puede insertar en application_accounts."
        )


def _existing_auth_account(
    connection: Connection, auth_user_id: str
) -> dict[str, object] | None:
    row = (
        connection.execute(
            text(
                """
            SELECT lower(email) AS email, student_id, role, active
            FROM public.application_accounts
            WHERE auth_user_id = :auth_user_id
            """
            ),
            {"auth_user_id": auth_user_id},
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row is not None else None


def _insert_administrator(
    connection: Connection, auth_user_id: str, email: str
) -> None:
    email_exists = connection.execute(
        text(
            """
            SELECT EXISTS (
                SELECT 1
                FROM public.application_accounts
                WHERE lower(email) = :email
            )
            """
        ),
        {"email": email},
    ).scalar_one()
    if email_exists:
        raise BootstrapError("Ese correo ya pertenece a otra cuenta; no se modificó.")

    inserted = (
        connection.execute(
            text(
                """
            INSERT INTO public.application_accounts
                (id, auth_user_id, student_id, email, role, active,
                 must_change_password, created_at)
            VALUES
                (gen_random_uuid()::text, :auth_user_id, NULL, :email,
                 'administrator', true, true, now())
            RETURNING lower(email) AS email, student_id, role, active,
                      must_change_password
            """
            ),
            {"auth_user_id": auth_user_id, "email": email},
        )
        .mappings()
        .one()
    )

    if not (
        inserted["email"] == email
        and inserted["student_id"] is None
        and inserted["role"] == "administrator"
        and inserted["active"] is True
        and inserted["must_change_password"] is True
    ):
        raise BootstrapError("No se pudo verificar el registro insertado.")


def _restored_administrator(
    connection: Connection, email: str
) -> dict[str, object] | None:
    row = (
        connection.execute(
            text(
                """
            SELECT id, lower(email) AS email, auth_user_id, student_id, role, active
            FROM public.application_accounts
            WHERE lower(email) = :email
            FOR UPDATE
            """
            ),
            {"email": email},
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row is not None else None


def _link_restored_administrator(
    connection: Connection,
    restored: dict[str, object],
    auth_user_id: str,
    email: str,
) -> None:
    if (
        restored["email"] != email
        or restored["auth_user_id"] is not None
        or restored["student_id"] is not None
        or restored["role"] != "administrator"
        or restored["active"] is not False
    ):
        raise BootstrapError(
            "Ese correo no corresponde a una cuenta Administradora restaurada; no se modificó."
        )

    linked = (
        connection.execute(
            text(
                """
            UPDATE public.application_accounts
            SET auth_user_id = :auth_user_id,
                active = true,
                must_change_password = true
            WHERE id = :account_id
              AND lower(email) = :email
              AND auth_user_id IS NULL
              AND student_id IS NULL
              AND role = 'administrator'
              AND active = false
            RETURNING id, lower(email) AS email, auth_user_id, student_id,
                      role, active, must_change_password
            """
            ),
            {
                "account_id": restored["id"],
                "auth_user_id": auth_user_id,
                "email": email,
            },
        )
        .mappings()
        .one_or_none()
    )
    if not linked or not (
        linked["id"] == restored["id"]
        and linked["email"] == email
        and linked["auth_user_id"] == auth_user_id
        and linked["student_id"] is None
        and linked["role"] == "administrator"
        and linked["active"] is True
        and linked["must_change_password"] is True
    ):
        raise BootstrapError("No se pudo verificar el vínculo restaurado.")


def _bootstrap(connection: Connection, auth_user_id: str, email: str) -> bool:
    _validate_connection(connection)
    existing = _existing_auth_account(connection, auth_user_id)
    if existing is not None:
        if (
            existing["email"] == email
            and existing["student_id"] is None
            and existing["role"] == "administrator"
            and existing["active"] is True
        ):
            return False
        raise BootstrapError(
            "Ese UUID Auth ya está vinculado a una cuenta distinta; no se modificó."
        )

    restored = _restored_administrator(connection, email)
    if restored is not None:
        _link_restored_administrator(connection, restored, auth_user_id, email)
        return True

    _insert_administrator(connection, auth_user_id, email)
    return True


def main() -> int:
    raw_url = os.environ.get("MIGRATION_DATABASE_URL")
    if not raw_url:
        print(
            "MIGRATION_DATABASE_URL no está configurada en el entorno.", file=sys.stderr
        )
        return 2

    engine = None
    try:
        database_url = _migration_url(raw_url)
        auth_user_id, email = _read_identity()
        engine = create_engine(
            database_url,
            hide_parameters=True,
            pool_pre_ping=True,
        )
        with engine.begin() as connection:
            created = _bootstrap(connection, auth_user_id, email)

        if created:
            print("Bootstrap completado; se exige cambio inicial de contraseña.")
        else:
            print(
                "La cuenta Administradora ya estaba vinculada; no se hicieron cambios."
            )
        return 0
    except BootstrapError as exc:
        print(f"Bootstrap detenido: {exc}", file=sys.stderr)
        return 2
    except (SQLAlchemyError, EOFError, OSError, ValueError):
        print(
            "Falló la conexión o la transacción; se revirtió y no se muestran datos sensibles.",
            file=sys.stderr,
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
