from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.database import get_engine, upgrade_database
from backend.app.routers.admin import router as administration_router
from backend.app.routers.auth import router as auth_router
from backend.app.routers.bookings import router as bookings_router
from backend.app.routers.calendar import router as calendar_router
from backend.app.routers.e2e_auth import router as e2e_auth_router
from backend.app.routers.exports import router as exports_router
from backend.app.routers.groups import router as groups_router
from backend.app.routers.portal import router as portal_router
from backend.app.routers.sessions import router as sessions_router
from backend.app.routers.students import router as students_router
from backend.app.services.common import DomainError
from backend.app.synthetic_auth import (
    synthetic_auth_mode,
    validate_synthetic_auth_environment,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_synthetic_auth_environment()
    upgrade_database()
    yield
    get_engine().dispose()


app = FastAPI(title="Belén Pilates API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        *(["http://127.0.0.1:5174"] if synthetic_auth_mode() == "e2e" else []),
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "apikey",
        "x-client-info",
        "x-supabase-api-version",
    ],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = [
        {
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg", "Invalid request."),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "mode": "shared" if get_engine().dialect.name == "postgresql" else "local",
    }


for router in (
    auth_router,
    administration_router,
    students_router,
    groups_router,
    sessions_router,
    bookings_router,
    calendar_router,
    portal_router,
    exports_router,
):
    app.include_router(router)

if synthetic_auth_mode() is not None:
    app.include_router(e2e_auth_router)


_frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
