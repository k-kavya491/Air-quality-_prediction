"""
Admin API — model retraining and version management.

POST /api/admin/retrain
    Trigger the weekly retraining workflow for a city.
    Optional dry_run=true skips actual training.

GET  /api/admin/registry
    Return the full model version registry.

POST /api/admin/promote/{version}
    Force-promote a candidate version to production.

GET  /api/admin/registry/current
    Return the current production version tag.
"""

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel
from typing import Optional

from services.model_registry import (
    get_registry,
    get_current_production,
    evaluate_candidate,
    promote,
)

router = APIRouter(prefix="/admin", tags=["admin"])

SUPPORTED_CITIES = {
    "visakhapatnam", "hyderabad", "delhi",
    "mumbai", "chennai", "bengaluru", "kolkata",
}


class RetrainRequest(BaseModel):
    city: str = "visakhapatnam"
    force_promote: bool = False
    dry_run: bool = False


@router.post("/retrain")
def trigger_retraining(body: RetrainRequest):
    """
    Trigger the weekly model retraining workflow synchronously.
    For long-running production use, run this as a background job.
    dry_run=true collects and merges data but skips actual training.
    """
    if body.city not in SUPPORTED_CITIES:
        raise HTTPException(status_code=404, detail=f"City '{body.city}' not supported")

    try:
        from services.retraining_workflow import run_retraining
        result = run_retraining(
            city_key=body.city,
            force_promote=body.force_promote,
            dry_run=body.dry_run,
        )
        return result
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Retraining failed: {exc}",
        ) from exc


@router.get("/registry")
def get_model_registry():
    """Return the full model version registry."""
    return get_registry()


@router.get("/registry/current")
def get_current_model():
    """Return the current production version tag."""
    version = get_current_production()
    return {
        "current_production": version,
        "has_production_model": version is not None,
    }


@router.get("/registry/{version}/evaluate")
def evaluate_version(version: str):
    """Evaluate whether a candidate version meets promotion criteria."""
    result = evaluate_candidate(version)
    if result["blocking"] and "not found" in str(result["blocking"]):
        raise HTTPException(status_code=404, detail=f"Version '{version}' not found")
    return result


@router.post("/promote/{version}")
def promote_version(version: str, force: bool = Query(False)):
    """
    Promote a candidate to production.
    Set force=true to bypass evaluation criteria.
    """
    result = promote(version, force=force)
    if not result["promoted"] and "not found" in str(result.get("details", {})):
        raise HTTPException(status_code=404, detail=f"Version '{version}' not found")
    return result
