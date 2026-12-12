from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.db_context import Actor
from backend.app.schemas import (
    StudentAccountWrite,
    StudentDeactivationWrite,
    StudentUpdateWrite,
    StudentWrite,
)
from backend.app.services import accounts, administration, sessions, students

router = APIRouter(
    prefix="/api/students",
    tags=["students"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]
Administrator = Annotated[Actor, Depends(require_administrator)]


@router.get("")
def list_students(
    engine: EngineDependency, q: str = Query(default="", max_length=120)
) -> list[dict]:
    return students.list_students(engine, q)


@router.post("", status_code=201)
def create_student(payload: StudentWrite, engine: EngineDependency) -> dict:
    return students.create_student(
        engine,
        {"name": payload.name, "phone": payload.phone, "groupIds": payload.group_ids},
    )


@router.get("/{student_id}")
def get_student(student_id: int, engine: EngineDependency) -> dict:
    return students.get_student(engine, student_id)


@router.put("/{student_id}")
def update_student(
    student_id: int,
    payload: StudentUpdateWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return students.update_student(
        engine,
        student_id,
        {"name": payload.name, "phone": payload.phone, "groupIds": payload.group_ids},
        actor,
        payload.reason,
    )


@router.delete("/{student_id}", status_code=204)
def deactivate_student(
    student_id: int,
    payload: StudentDeactivationWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> None:
    auth_user_id = administration.deactivate_student_access(
        engine, student_id, actor, payload.reason
    )
    accounts.ban_auth_user(auth_user_id)


@router.get("/{student_id}/sessions")
def list_student_sessions(
    student_id: int,
    engine: EngineDependency,
    start: date | None = None,
    end: date | None = None,
) -> list[dict]:
    return sessions.list_student_sessions(engine, student_id, start, end)


@router.post("/{student_id}/account", status_code=201)
def create_student_account(
    student_id: int,
    payload: StudentAccountWrite,
    engine: EngineDependency,
) -> dict:
    return accounts.create_student_account(
        engine,
        student_id,
        payload.email,
        payload.initial_password.get_secret_value(),
    )
