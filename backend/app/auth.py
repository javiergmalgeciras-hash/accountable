from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.engine import Engine

from backend.app.database import get_engine
from backend.app.db_context import Actor, authenticated_subject
from backend.app.services import accounts
from backend.app.services.common import DomainError

EngineDependency = Annotated[Engine, Depends(get_engine)]


async def session_actor(
    request: Request, engine: EngineDependency
) -> AsyncIterator[Actor]:
    authorization = request.headers.get("authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if scheme.casefold() != "bearer" or not separator or not token.strip():
        raise DomainError("Inicia sesión para continuar.", 401)
    user = accounts.authenticate_token(token.strip())
    actor = accounts.load_actor(engine, user["auth_user_id"])
    if not actor or actor.email != user["email"]:
        raise DomainError(
            "La cuenta no está vinculada a un usuario de la escuela.", 403
        )
    if not actor.active:
        raise DomainError("La cuenta está desactivada.", 403)
    with authenticated_subject(actor.auth_user_id):
        yield actor


async def require_actor(actor: Annotated[Actor, Depends(session_actor)]) -> Actor:
    if actor.must_change_password:
        raise DomainError("Cambia la contraseña inicial para continuar.", 403)
    return actor


async def require_administrator(
    actor: Annotated[Actor, Depends(require_actor)],
) -> Actor:
    if actor.role != "administrator":
        raise DomainError("Esta acción requiere una cuenta Administradora.", 403)
    return actor


async def require_student(actor: Annotated[Actor, Depends(require_actor)]) -> Actor:
    if actor.role != "student" or actor.student_id is None:
        raise DomainError("Esta acción requiere una cuenta de Alumno.", 403)
    return actor
