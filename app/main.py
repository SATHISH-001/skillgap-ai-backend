import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import INSECURE_DEFAULT_SECRET, settings
from app.core.exceptions import register_handlers
from app.core.logging import setup_logging
from app.database.init_db import init_db
from app.services import activity_service  # noqa: F401  (registers event hooks)
from app.middleware.request_logging import RequestLoggingMiddleware

setup_logging(settings.DEBUG)

if settings.ENVIRONMENT == "production" and (settings.JWT_SECRET_KEY == INSECURE_DEFAULT_SECRET or settings.DEBUG):
    raise RuntimeError("Set a strong JWT_SECRET_KEY and DEBUG=false in production.")

_origins = [o.strip().rstrip("/") for o in settings.CORS_ORIGINS.split(",") if o.strip()]
if settings.ENVIRONMENT == "production" and "*" in _origins:
    raise RuntimeError("List your frontend origins in CORS_ORIGINS; '*' is not allowed in production.")

async def _reminder_loop():
    """Sends each opted-in learner one daily-task reminder. Sleeps first so startup stays fast."""
    from app.database.session import SessionLocal
    from app.services.study_plan_service import run_reminders

    def once():
        with SessionLocal() as db:
            run_reminders(db)
    while True:
        await asyncio.sleep(900)
        try:
            await asyncio.to_thread(once)
        except Exception:
            logging.getLogger("skillgap").exception("Reminder run failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.AUTO_CREATE_TABLES:
        init_db()
    if settings.AUTO_SEED:
        from app.database.session import SessionLocal
        from app.utils.seeding import ensure_seeded
        with SessionLocal() as db:
            if ensure_seeded(db):
                logging.getLogger("skillgap").info("Empty database: seeded skills, careers and draft questions")
    logging.getLogger("skillgap").info("%s started (%s)", settings.APP_NAME, settings.ENVIRONMENT)
    reminders = asyncio.create_task(_reminder_loop())
    yield
    reminders.cancel()


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan, docs_url="/docs" if settings.DEBUG else None, redoc_url=None)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])
register_handlers(app)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
