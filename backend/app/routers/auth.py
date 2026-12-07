from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.engine import Engine

from backend.app.auth import session_actor
from backend.app.database import get_engine
from backend.app.db_context import Actor
from backend.app.schemas import PasswordChange
from backend.app.services import accounts
from backend.app.services.common import DomainError

router = APIRouter(prefix="/api/auth", tags=["auth"])
EngineDependency = Annotated[Engine, Depends(get_engine)]
SessionActor = Annotated[Actor, Depends(session_actor)]


@router.get("/config")
def get_auth_config() -> dict[str, str]:
    return accounts.public_auth_config()


@router.get("/session")
def get_session(actor: SessionActor) -> dict:
    return {
        "authenticated": True,
        "role": actor.role,
        "studentId": actor.student_id,
        "mustChangePassword": actor.must_change_password,
        "email": actor.email,
    }


@router.post("/change-initial-password")
def change_initial_password(
    payload: PasswordChange,
    engine: EngineDependency,
    actor: SessionActor,
) -> dict[str, bool]:
    if not actor.must_change_password:
        raise DomainError("No hay un cambio inicial pendiente.", 409)
    accounts.update_auth_password(
        actor.auth_user_id, payload.password.get_secret_value()
    )
    accounts.mark_initial_password_changed(engine, actor)
    return {"mustChangePassword": False}


@router.post("/sign-out", status_code=204)
def sign_out(request: Request, actor: SessionActor) -> Response:
    del actor
    _scheme, _separator, token = request.headers.get("authorization", "").partition(" ")
    accounts.sign_out_token(token.strip())
    return Response(status_code=204)
