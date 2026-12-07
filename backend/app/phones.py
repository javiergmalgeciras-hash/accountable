import re
from importlib import import_module
from typing import Any

from backend.app.services.common import DomainError

phonenumbers: Any
try:
    phonenumbers = import_module("phonenumbers")
except (
    ImportError
):  # Keep the local test harness usable before optional setup is installed.
    phonenumbers = None


def normalize_phone(value: str) -> str:
    raw = value.strip()
    if not raw:
        raise DomainError("El teléfono del alumno es obligatorio.")
    if phonenumbers is not None:
        try:
            parsed = phonenumbers.parse(raw, "ES")
        except phonenumbers.NumberParseException as exc:
            raise DomainError("Indica un teléfono válido.") from exc
        if not phonenumbers.is_valid_number(parsed):
            raise DomainError("Indica un teléfono válido.")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

    compact = re.sub(r"[\s().-]", "", raw)
    if compact.startswith("00"):
        compact = "+" + compact[2:]
    if compact.startswith("+"):
        digits = compact[1:]
    else:
        digits = compact
        if len(digits) == 9:
            compact = "+34" + digits
            digits = compact[1:]
    if not digits.isdigit() or not 8 <= len(digits) <= 15:
        raise DomainError("Indica un teléfono válido.")
    return "+" + digits
