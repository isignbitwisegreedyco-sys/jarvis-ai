"""Health, 12-system architecture, roadmap checklist, project intelligence, and benchmark routes."""

from __future__ import annotations

from fastapi import APIRouter

from backend.core.config import settings
from backend.core.orchestrator import orchestrator
from backend.core.project_intelligence import inspect_project
from backend.core.roadmap_checklist import get_roadmap_summary, run_acceptance_checks

router = APIRouter(prefix="/api/status", tags=["status"])


@router.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "app": settings.app_name,
        "version": settings.app_version,
        "env": settings.app_env,
        "fast_mode": settings.fast_mode,
        "always_awake": settings.always_awake,
        "cloud_configured": settings.cloud_configured,
    }


@router.get("/architecture")
def architecture() -> dict:
    return orchestrator.architecture_status()


@router.get("/roadmap")
def roadmap() -> dict:
    return get_roadmap_summary()


@router.get("/project")
def project_info() -> dict:
    return inspect_project()


@router.get("/benchmark")
def benchmark() -> dict:
    return run_acceptance_checks()
