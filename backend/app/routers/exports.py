from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.services import exports

router = APIRouter(
    prefix="/api/exports",
    tags=["exports"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]


@router.get("/json")
def download_json(engine: EngineDependency) -> Response:
    content, filename = exports.export_json(engine)
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/xlsx")
def download_xlsx(engine: EngineDependency) -> Response:
    content, filename = exports.export_xlsx(engine)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
