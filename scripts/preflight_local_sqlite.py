"""Check a persistent local SQLite database before running Alembic."""

from pathlib import Path
import sys

from sqlalchemy.engine import make_url

from backend.app.database import _ROOT, database_url
from backend.app.preflight import check_local_sqlite


def main() -> int:
    url = make_url(database_url())
    if url.drivername != "sqlite" or not url.database or url.database == ":memory:":
        print("No hay una base SQLite persistente que revisar.")
        return 0

    path = Path(url.database)
    if not path.is_absolute():
        path = (_ROOT / path).resolve()
    if not path.exists():
        print("La base SQLite todavía no existe; no hay filas incompatibles.")
        return 0

    issues = check_local_sqlite(path)
    if not issues:
        print("Preflight correcto: los teléfonos existentes cumplen E.164 y unicidad.")
        return 0

    for issue in issues:
        print(f"Alumno {issue['studentId']}: {issue['kind']}")
    print(
        "La migración se detendrá antes de DDL. Completa o corrige los datos "
        "desde la fuente del centro y vuelve a ejecutar el preflight."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
