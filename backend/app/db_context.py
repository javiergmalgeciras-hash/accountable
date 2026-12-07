import json
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass


@dataclass(frozen=True)
class AuthSubject:
    auth_user_id: str

    @property
    def claims_json(self) -> str:
        return json.dumps({"sub": self.auth_user_id}, separators=(",", ":"))


@dataclass(frozen=True)
class Actor:
    account_id: str
    auth_user_id: str
    role: str
    student_id: int | None
    email: str
    active: bool
    must_change_password: bool


@dataclass(frozen=True)
class TransactionSettings:
    read_only: bool = False


_auth_subject: ContextVar[AuthSubject | None] = ContextVar(
    "pilates_auth_subject", default=None
)
_transaction_settings: ContextVar[TransactionSettings | None] = ContextVar(
    "pilates_transaction_settings", default=None
)


def current_auth_subject() -> AuthSubject | None:
    return _auth_subject.get()


def current_transaction_settings() -> TransactionSettings:
    return _transaction_settings.get() or TransactionSettings()


@contextmanager
def authenticated_subject(auth_user_id: str) -> Generator[None, None, None]:
    token: Token = _auth_subject.set(AuthSubject(auth_user_id))
    try:
        yield
    finally:
        _auth_subject.reset(token)


@contextmanager
def read_only_snapshot() -> Generator[None, None, None]:
    token = _transaction_settings.set(TransactionSettings(read_only=True))
    try:
        yield
    finally:
        _transaction_settings.reset(token)
