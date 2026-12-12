"""Guardrails for local and end-to-end synthetic authentication."""

import os

from backend.app.database import database_url


def is_production_environment() -> bool:
    configured_environment = os.environ.get("PILATES_ENV", "").strip().casefold()
    render_environment = os.environ.get("RENDER", "").strip().casefold()
    return (
        configured_environment in {"prod", "production"}
        or render_environment
        in {
            "1",
            "true",
            "yes",
        }
        or bool(os.environ.get("RENDER_SERVICE_ID", "").strip())
    )


def synthetic_auth_requested() -> bool:
    return (
        os.environ.get("PILATES_E2E_AUTH") == "1"
        or os.environ.get("PILATES_LOCAL_AUTH") == "1"
    )


def synthetic_auth_mode() -> str | None:
    if is_production_environment() or not synthetic_auth_requested():
        return None

    try:
        if not database_url().startswith("sqlite:"):
            return None
    except ValueError:
        return None

    if os.environ.get("PILATES_E2E_AUTH") == "1":
        return "e2e"
    return "local"


def validate_synthetic_auth_environment() -> None:
    if not synthetic_auth_requested():
        return
    if is_production_environment():
        raise RuntimeError("La autenticación sintética está desactivada en producción.")
    if not database_url().startswith("sqlite:"):
        raise RuntimeError("La autenticación sintética solo se permite con SQLite.")


def require_development_sqlite(url: str) -> None:
    if is_production_environment():
        raise RuntimeError(
            "Los comandos de datos locales están desactivados en producción."
        )
    if not url.startswith("sqlite:"):
        raise RuntimeError("Los comandos de datos locales solo admiten SQLite.")
