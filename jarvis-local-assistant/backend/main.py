"""FastAPI entrypoint for the modular JARVIS Local Assistant backend."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes_status import router as status_router
from backend.api.routes_tasks import router as tasks_router
from backend.api.routes_voice import router as voice_router
from backend.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Modular hybrid local + cloud backend for Iron Man JARVIS AI.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(status_router)
app.include_router(voice_router)
app.include_router(tasks_router)


@app.get("/")
def root() -> dict:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/status/health",
        "architecture": "/api/status/architecture",
    }
