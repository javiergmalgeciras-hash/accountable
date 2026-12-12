import os
import uuid

import httpx
from sqlalchemy import insert, select, text, update
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from backend.app.db_context import Actor, authenticated_subject
from backend.app.services.common import DomainError, now_local
from backend.app.synthetic_auth import synthetic_auth_mode
from backend.app.tables import application_accounts


def _synthetic_auth_enabled() -> bool:
    return synthetic_auth_mode() is not None


def _supabase_settings() -> tuple[str, str, str]:
    base_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    publishable_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
    secret_key = os.environ.get("SUPABASE_SECRET_KEY", "")
    if not base_url or not publishable_key:
        raise DomainError("La autenticación no está configurada.", 503)
    return base_url, publishable_key, secret_key


def public_auth_config() -> dict[str, str]:
    mode = synthetic_auth_mode()
    if mode == "e2e":
        return {"url": "http://127.0.0.1:8001", "publishableKey": "e2e-public"}
    if mode == "local":
        return {"url": "http://127.0.0.1:8000", "publishableKey": "local-public"}
    base_url, publishable_key, _secret_key = _supabase_settings()
    return {"url": base_url, "publishableKey": publishable_key}


def authenticate_token(token: str) -> dict:
    if _synthetic_auth_enabled():
        from backend.app.routers.e2e_auth import authenticate_test_token

        user = authenticate_test_token(token)
        if user:
            return user
        raise DomainError("La sesión no es válida.", 401)
    base_url, publishable_key, _ = _supabase_settings()
    try:
        response = httpx.get(
            f"{base_url}/auth/v1/user",
            headers={"apikey": publishable_key, "Authorization": f"Bearer {token}"},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise DomainError(
            "El servicio de autenticación no está disponible.", 503
        ) from exc
    if response.status_code == 401:
        raise DomainError("La sesión ha caducado. Inicia sesión de nuevo.", 401)
    if response.status_code >= 500:
        raise DomainError("El servicio de autenticación no está disponible.", 503)
    if response.status_code != 200:
        raise DomainError("La sesión no es válida.", 401)
    try:
        user = response.json()
        user_id = str(uuid.UUID(user["id"]))
        email = user["email"].strip().casefold()
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise DomainError("La respuesta de autenticación no es válida.", 401) from exc
    if not email:
        raise DomainError("La cuenta no tiene un correo válido.", 403)
    return {"auth_user_id": user_id, "email": email}


def load_actor(engine, auth_user_id: str) -> Actor | None:
    with authenticated_subject(auth_user_id), engine.connect() as connection:
        if connection.dialect.name == "postgresql":
            row = (
                connection.execute(
                    text("SELECT * FROM public.app_lookup_account(:auth_user_id)"),
                    {"auth_user_id": auth_user_id},
                )
                .mappings()
                .first()
            )
        else:
            row = (
                connection.execute(
                    select(application_accounts).where(
                        application_accounts.c.auth_user_id == auth_user_id
                    )
                )
                .mappings()
                .first()
            )
    if not row:
        return None
    return Actor(
        account_id=str(row["id"]),
        auth_user_id=auth_user_id,
        role=row["role"],
        student_id=row["student_id"],
        email=row["email"].casefold(),
        active=row["active"],
        must_change_password=row["must_change_password"],
    )


def create_auth_user(email: str, initial_password: str) -> dict:
    if _synthetic_auth_enabled():
        from backend.app.routers.e2e_auth import create_test_auth_user

        return create_test_auth_user(email, initial_password)
    base_url, _publishable_key, secret_key = _supabase_settings()
    if not secret_key:
        raise DomainError("La administración de cuentas no está configurada.", 503)
    try:
        response = httpx.post(
            f"{base_url}/auth/v1/admin/users",
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            json={"email": email, "password": initial_password, "email_confirm": True},
            timeout=8.0,
        )
    except httpx.HTTPError as exc:
        raise DomainError("No se pudo crear la cuenta de acceso.", 503) from exc
    if response.status_code >= 500:
        raise DomainError("No se pudo crear la cuenta de acceso.", 503)
    if response.status_code not in (200, 201):
        raise DomainError("Supabase rechazó la creación de la cuenta.", 422)
    try:
        user = response.json()
        auth_user_id = str(uuid.UUID(user["id"]))
        returned_email = user["email"].strip().casefold()
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise DomainError("Supabase devolvió una cuenta no válida.", 502) from exc
    if returned_email != email.casefold():
        delete_auth_user(auth_user_id)
        raise DomainError("No se pudo verificar el correo de la nueva cuenta.", 502)
    return {"auth_user_id": auth_user_id, "email": returned_email}


def update_auth_password(auth_user_id: str, new_password: str) -> None:
    if _synthetic_auth_enabled():
        from backend.app.routers.e2e_auth import update_test_auth_password

        update_test_auth_password(auth_user_id, new_password)
        return
    base_url, _publishable_key, secret_key = _supabase_settings()
    if not secret_key:
        raise DomainError("La administración de cuentas no está configurada.", 503)
    try:
        response = httpx.put(
            f"{base_url}/auth/v1/admin/users/{auth_user_id}",
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            json={"password": new_password},
            timeout=8.0,
        )
    except httpx.HTTPError as exc:
        raise DomainError("No se pudo actualizar la contraseña.", 503) from exc
    if response.status_code < 200 or response.status_code >= 300:
        raise DomainError("No se pudo actualizar la contraseña.", 502)


def delete_auth_user(auth_user_id: str) -> None:
    if _synthetic_auth_enabled():
        from backend.app.routers.e2e_auth import delete_test_auth_user

        delete_test_auth_user(auth_user_id)
        return
    base_url, _publishable_key, secret_key = _supabase_settings()
    if not secret_key:
        raise DomainError(
            "La administración de cuentas no está configurada para limpiar Auth.",
            503,
        )
    try:
        response = httpx.delete(
            f"{base_url}/auth/v1/admin/users/{auth_user_id}",
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            timeout=8.0,
        )
    except httpx.HTTPError as exc:
        raise DomainError(
            "No se pudo limpiar la cuenta Auth tras fallar su vinculación.", 503
        ) from exc
    if response.status_code != 404 and not 200 <= response.status_code < 300:
        raise DomainError(
            "No se pudo limpiar la cuenta Auth tras fallar su vinculación.", 502
        )


def _account_integrity_error(error: IntegrityError) -> DomainError | None:
    original = error.orig
    sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
    message = str(original).casefold()
    if sqlstate == "23503" or "foreign key constraint failed" in message:
        return DomainError("No se encontró el alumno activo.", 404)
    if sqlstate in {"23505", "23514"} or any(
        fragment in message
        for fragment in ("unique constraint failed", "check constraint failed")
    ):
        return DomainError(
            "Ya existe una cuenta para el alumno o el correo ya está en uso.", 409
        )
    return None


def create_student_account(engine, student_id: int, email: str, password: str) -> dict:
    normalized_email = email.strip().casefold()
    if "@" not in normalized_email or len(normalized_email) > 254:
        raise DomainError("Indica un correo válido.")
    if not password.strip():
        raise DomainError("La contraseña inicial es obligatoria.")
    created_auth = create_auth_user(normalized_email, password)
    account_id = str(uuid.uuid4())
    try:
        if engine.dialect.name == "postgresql":
            with engine.begin() as connection:
                result = connection.execute(
                    text(
                        "SELECT public.app_link_restored_student_account("
                        ":auth_user_id, :student_id, :email)"
                    ),
                    {
                        "auth_user_id": created_auth["auth_user_id"],
                        "student_id": student_id,
                        "email": normalized_email,
                    },
                ).scalar_one_or_none()
                if result is None:
                    result = connection.execute(
                        text(
                            "SELECT public.app_create_student_account("
                            ":account_id, :auth_user_id, :student_id, :email)"
                        ),
                        {
                            "account_id": account_id,
                            "auth_user_id": created_auth["auth_user_id"],
                            "student_id": student_id,
                            "email": normalized_email,
                        },
                    ).scalar_one()
                account_id = str(result)
        else:
            with engine.begin() as connection:
                restored = (
                    connection.execute(
                        select(application_accounts).where(
                            application_accounts.c.student_id == student_id
                        )
                    )
                    .mappings()
                    .first()
                )
                if restored:
                    if (
                        restored.role != "student"
                        or restored.auth_user_id is not None
                        or restored.active
                        or restored.email.casefold() != normalized_email
                    ):
                        raise DomainError(
                            "El registro existente no permite volver a vincular esta cuenta.",
                            409,
                        )
                    account_id = restored.id
                    connection.execute(
                        update(application_accounts)
                        .where(
                            application_accounts.c.id == restored.id,
                            application_accounts.c.auth_user_id.is_(None),
                            application_accounts.c.active.is_(False),
                        )
                        .values(
                            auth_user_id=created_auth["auth_user_id"],
                            active=True,
                            must_change_password=True,
                        )
                    )
                else:
                    connection.execute(
                        insert(application_accounts).values(
                            id=account_id,
                            auth_user_id=created_auth["auth_user_id"],
                            student_id=student_id,
                            email=normalized_email,
                            role="student",
                            active=True,
                            must_change_password=True,
                            created_at=now_local(),
                        )
                    )
    except Exception as exc:
        delete_auth_user(created_auth["auth_user_id"])
        if isinstance(exc, IntegrityError):
            domain_error = _account_integrity_error(exc)
            if domain_error is not None:
                raise domain_error from exc
        raise
    return {"accountId": account_id, "studentId": student_id, "email": normalized_email}


def mark_initial_password_changed(engine, actor: Actor) -> None:
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(
                text(
                    "SELECT public.app_complete_initial_password_change(:auth_user_id)"
                ),
                {"auth_user_id": actor.auth_user_id},
            )
    else:
        with engine.begin() as connection:
            result = connection.execute(
                update(application_accounts)
                .where(
                    application_accounts.c.id == actor.account_id,
                    application_accounts.c.auth_user_id == actor.auth_user_id,
                    application_accounts.c.active.is_(True),
                    application_accounts.c.must_change_password.is_(True),
                )
                .values(must_change_password=False)
            )
            if result.rowcount != 1:
                raise DomainError(
                    "La cuenta ya no permite el cambio de contraseña.", 403
                )


def deactivate_account_in_connection(
    connection: Connection, student_id: int
) -> str | None:
    if connection.dialect.name == "postgresql":
        return connection.execute(
            text("SELECT public.app_deactivate_student_account(:student_id)"),
            {"student_id": student_id},
        ).scalar_one_or_none()
    row = connection.execute(
        select(application_accounts.c.id, application_accounts.c.auth_user_id).where(
            application_accounts.c.student_id == student_id
        )
    ).first()
    if row:
        connection.execute(
            update(application_accounts)
            .where(application_accounts.c.id == row.id)
            .values(active=False)
        )
        return row.auth_user_id
    return None


def deactivate_account(engine, student_id: int) -> str | None:
    with engine.begin() as connection:
        return deactivate_account_in_connection(connection, student_id)


def ban_auth_user(auth_user_id: str | None) -> None:
    if not auth_user_id:
        return
    if _synthetic_auth_enabled():
        return
    base_url, _publishable_key, secret_key = _supabase_settings()
    if not secret_key:
        return
    try:
        httpx.put(
            f"{base_url}/auth/v1/admin/users/{auth_user_id}",
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            json={"ban_duration": "876000h"},
            timeout=8.0,
        )
    except httpx.HTTPError:
        return


def sign_out_token(token: str) -> None:
    if _synthetic_auth_enabled():
        del token
        return
    base_url, publishable_key, _secret_key = _supabase_settings()
    try:
        response = httpx.post(
            f"{base_url}/auth/v1/logout",
            headers={"apikey": publishable_key, "Authorization": f"Bearer {token}"},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise DomainError("No se pudo cerrar la sesión en el servidor.", 503) from exc
    if response.status_code not in (200, 204):
        raise DomainError("No se pudo cerrar la sesión en el servidor.", 502)
