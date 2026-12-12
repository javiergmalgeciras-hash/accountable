import uuid

from fastapi import APIRouter, HTTPException, Request, Response

from backend.app.services.common import DomainError
from backend.app.synthetic_auth import synthetic_auth_mode

router = APIRouter(prefix="/auth/v1", tags=["e2e-auth"])

_TEST_USERS = {
    "admin@example.test": (
        "admin-test-password",
        "e2e-admin-token",
        "00000000-0000-4000-8000-000000000101",
    ),
    "student@example.test": (
        "student-test-password",
        "e2e-student-token",
        "00000000-0000-4000-8000-000000000102",
    ),
    "pending@example.test": (
        "pending-test-password",
        "e2e-pending-token",
        "00000000-0000-4000-8000-000000000103",
    ),
    "pending-admin@example.test": (
        "pending-admin-test-password",
        "e2e-pending-admin-token",
        "00000000-0000-4000-8000-000000000104",
    ),
}
_REFRESH_USERS: dict[str, str] = {}


def _require_e2e_mode() -> None:
    if synthetic_auth_mode() is None:
        raise HTTPException(status_code=404, detail="Not found")


def _session_user(email: str, user_id: str) -> dict[str, object]:
    return {
        "id": user_id,
        "aud": "authenticated",
        "role": "authenticated",
        "email": email,
        "app_metadata": {"provider": "email", "providers": ["email"]},
        "user_metadata": {},
        "identities": [],
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }


def authenticate_test_token(token: str) -> dict[str, str] | None:
    _require_e2e_mode()
    for email, (_password, test_token, user_id) in _TEST_USERS.items():
        if token == test_token:
            return {"auth_user_id": user_id, "email": email}
    return None


def create_test_auth_user(email: str, password: str) -> dict[str, str]:
    _require_e2e_mode()
    normalized_email = email.strip().casefold()
    if normalized_email in _TEST_USERS:
        raise DomainError("Supabase rechazó la creación de la cuenta.", 422)
    user_id = str(uuid.uuid4())
    token = f"e2e-created-{uuid.uuid4()}"
    _TEST_USERS[normalized_email] = (password, token, user_id)
    return {"auth_user_id": user_id, "email": normalized_email}


def update_test_auth_password(auth_user_id: str, password: str) -> None:
    _require_e2e_mode()
    for email, (_current_password, token, user_id) in _TEST_USERS.items():
        if user_id == auth_user_id:
            _REFRESH_USERS[f"refresh-{token}"] = email
            _TEST_USERS[email] = (password, f"e2e-updated-{uuid.uuid4()}", user_id)
            return
    raise DomainError("No se pudo actualizar la contraseña.", 502)


def delete_test_auth_user(auth_user_id: str) -> None:
    _require_e2e_mode()
    for email, (_password, _token, user_id) in list(_TEST_USERS.items()):
        if user_id == auth_user_id and email not in {
            "admin@example.test",
            "student@example.test",
            "pending@example.test",
            "pending-admin@example.test",
        }:
            del _TEST_USERS[email]
            for refresh_token, refresh_email in list(_REFRESH_USERS.items()):
                if refresh_email == email:
                    del _REFRESH_USERS[refresh_token]
            return


@router.post("/token")
async def issue_test_session(request: Request) -> dict[str, object]:
    _require_e2e_mode()
    grant_type = request.query_params.get("grant_type")
    payload = await request.json()
    if grant_type == "password":
        email = str(payload.get("email", "")).casefold()
        user = _TEST_USERS.get(email)
        if not user or payload.get("password") != user[0]:
            raise HTTPException(status_code=400, detail="Credenciales inválidas")
        token = user[1]
    elif grant_type == "refresh_token":
        refresh_token = payload.get("refresh_token")
        email = _REFRESH_USERS.pop(str(refresh_token), None)
        if email is None:
            email = next(
                (
                    user_email
                    for user_email, user in _TEST_USERS.items()
                    if refresh_token == f"refresh-{user[1]}"
                ),
                None,
            )
        if email is None or email not in _TEST_USERS:
            raise HTTPException(status_code=400, detail="Refresh token inválido")
        user = _TEST_USERS[email]
        token = user[1]
    else:
        raise HTTPException(status_code=400, detail="Grant no admitido")
    return {
        "access_token": token,
        "refresh_token": f"refresh-{token}",
        "expires_in": 3600,
        "token_type": "bearer",
        "user": _session_user(email, user[2]),
    }


@router.post("/logout", status_code=204)
def logout_test_session() -> Response:
    _require_e2e_mode()
    return Response(status_code=204)
