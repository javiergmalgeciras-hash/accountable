import os

from fastapi import APIRouter, HTTPException, Request, Response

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
}


def _require_e2e_mode() -> None:
    if os.environ.get("PILATES_E2E_AUTH") != "1":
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
        user_match = next(
            (
                (email, user)
                for email, user in _TEST_USERS.items()
                if refresh_token == f"refresh-{user[1]}"
            ),
            None,
        )
        if user_match is None:
            raise HTTPException(status_code=400, detail="Refresh token inválido")
        email, user = user_match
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
