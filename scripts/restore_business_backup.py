"""Restore a versioned Pilates business-data export into an empty database."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.database import make_migration_engine, upgrade_database
from backend.app.services.common import DomainError
from backend.app.services.exports import restore_business_backup


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path, help="Ruta del archivo de copia JSON")
    arguments = parser.parse_args()
    migration_url = os.environ.get("MIGRATION_DATABASE_URL")
    if not migration_url:
        parser.error("MIGRATION_DATABASE_URL debe apuntar al destino vacío.")
    try:
        payload = json.loads(arguments.backup.read_text(encoding="utf-8"))
        upgrade_database(migration_url)
        engine = make_migration_engine()
        try:
            restore_business_backup(engine, payload)
        finally:
            engine.dispose()
    except (OSError, json.JSONDecodeError, DomainError, ValueError) as exc:
        print(f"No se restauró la copia: {exc}", file=sys.stderr)
        return 1
    print("Restauración de datos de negocio completada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
