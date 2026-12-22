"""SkillBridge API entry point. Interactive API docs (Swagger UI) are served at /docs."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError

from .config import get_settings
from .routers import (
    admin, applications, auth, calendar, cv, dev, employers, feedback, growth, interviews, notifications,
    opportunities, portfolio, reviews, skills, students,
)

log = logging.getLogger("skillbridge")

app = FastAPI(
    title="SkillBridge API",
    version="0.1.0",
    description="Smart internship and project matching platform (first implementation).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Invalid data is answered with 400 and one message per field (the SRS error convention)."""
    errors: dict[str, str] = {}
    for err in exc.errors():
        loc = [str(p) for p in err["loc"] if p not in ("body", "query", "path")]
        field = ".".join(loc) or "request"
        message = err["msg"].removeprefix("Value error, ")
        errors.setdefault(field, message)
    return JSONResponse(status_code=400, content={"detail": "Invalid data", "errors": errors})


@app.exception_handler(OperationalError)
@app.exception_handler(InterfaceError)
async def database_unavailable_handler(request: Request, exc: Exception):
    """The database cannot be reached: nothing was saved, and the client can try again (NFR-R2, NFR-R3)."""
    log.error("Database unavailable on %s %s: %s", request.method, request.url.path, exc.__class__.__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "SkillBridge is temporarily unavailable. Nothing was saved. Please try again in a moment."},
        headers={"Retry-After": "10"},
    )


for module in (
    auth, skills, students, cv, growth, portfolio, employers, opportunities, applications,
    interviews, feedback, notifications, calendar, reviews, admin, dev,
):
    app.include_router(module.router, prefix="/api")


@app.get("/api/health", tags=["System"])
def health():
    return {"status": "ok"}
