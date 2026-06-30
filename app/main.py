"""
HotVoice Backend — Personal Safety API
Author: claraHot
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.database import engine, Base
from app.core.config import settings

# Import all models to ensure table creation
from app.models import user  # noqa
from app.models import models  # noqa

from app.api.routes import auth, users, contacts, alerts, safezones, checkin, scam, utils
from app.services.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Base de données initialisée.")
    start_scheduler()
    yield
    # Shutdown
    stop_scheduler()
    logger.info("👋 HotVoice arrêté.")


app = FastAPI(
    title="HotVoice API",
    description=(
        "API de sécurité personnelle — déclenchement d'alerte par voix, "
        "géolocalisation, photo, contacts de confiance, Scam Shield, "
        "dead man's switch et suivi temps réel."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow all origins in dev, restrict in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files (uploaded photos)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Routers
PREFIX = "/api"
app.include_router(auth.router, prefix=PREFIX)
app.include_router(users.router, prefix=PREFIX)
app.include_router(contacts.router, prefix=PREFIX)
app.include_router(alerts.router, prefix=PREFIX)
app.include_router(safezones.router, prefix=PREFIX)
app.include_router(checkin.router, prefix=PREFIX)
app.include_router(scam.router, prefix=PREFIX)
app.include_router(utils.router, prefix=PREFIX)


@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "service": "HotVoice API", "version": "1.0.0"}


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Erreur inattendue : {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur."})
