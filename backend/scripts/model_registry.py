"""
Model version registry and promotion service (Task 12).

Manages trained model versions and ensures a new model is only
promoted to production after it meets defined evaluation criteria.

Storage: JSON file at models/registry.json
Production models: models/lstm_model.keras and models/gru_model.keras

Promotion criteria (configurable):
  - GRU 1-hour MAE must be <= MAX_MAE_1H (default 25.0)
  - GRU 24-hour MAE must be <= MAX_MAE_24H (default 50.0)
  - New model must improve on current production by >= IMPROVEMENT_THRESHOLD
"""
from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

BASE = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE / "models"
EXPERIMENTS_DIR = MODEL_DIR / "experiments"
REGISTRY_PATH = MODEL_DIR / "registry.json"

# Promotion criteria
MAX_MAE_1H = 25.0        # GRU 1-hour MAE ceiling
MAX_MAE_24H = 50.0       # GRU 24-hour MAE ceiling
IMPROVEMENT_THRESHOLD = 0.02  # 2% improvement required over current production


def _load_registry() -> dict:
    path = REGISTRY_PATH
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "current_production": None,
        "versions": [],
    }


def _save_registry(registry: dict) -> None:
    import services.model_registry as _self
    _self.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    _self.REGISTRY_PATH.write_text(
        json.dumps(registry, indent=2, default=str),
        encoding="utf-8",
    )


def register_candidate(
    version_tag: str,
    lstm_path: Path,
    gru_path: Path,
    scaler_path: Path,
    metrics: dict,
) -> dict:
    """
    Register a newly trained model candidate.
    metrics format: {model: {horizon_hours: {mae, rmse}}}
    e.g. {"gru": {1: {"mae": 11.5, "rmse": 12.0}, 24: {...}}}

    Returns the version entry added to the registry.
    """
    registry = _load_registry()

    entry = {
        "version": version_tag,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "lstm_path": str(lstm_path),
        "gru_path": str(gru_path),
        "scaler_path": str(scaler_path),
        "metrics": metrics,
        "promoted": False,
        "promotion_reason": None,
    }
    registry["versions"].append(entry)
    _save_registry(registry)
    logger.info("Registered model candidate: %s", version_tag)
    return entry


def evaluate_candidate(version_tag: str) -> dict:
    """
    Evaluate whether a candidate meets promotion criteria.
    Returns {"eligible": bool, "reasons": list[str], "blocking": list[str]}.
    """
    registry = _load_registry()
    candidate = next(
        (v for v in registry["versions"] if v["version"] == version_tag), None
    )
    if candidate is None:
        return {"eligible": False, "reasons": [], "blocking": [f"Version {version_tag} not found"]}

    metrics = candidate.get("metrics", {})
    gru_metrics = metrics.get("gru", {})

    reasons = []
    blocking = []

    # Criterion 1: GRU 1-hour MAE (key may be int or str after JSON round-trip)
    gru_1h = gru_metrics.get(1) or gru_metrics.get("1") or {}
    gru_1h_mae = gru_1h.get("mae") if isinstance(gru_1h, dict) else None
    if gru_1h_mae is None:
        blocking.append("Missing GRU 1-hour MAE metric")
    elif gru_1h_mae > MAX_MAE_1H:
        blocking.append(
            f"GRU 1-hour MAE {gru_1h_mae:.2f} exceeds ceiling {MAX_MAE_1H}"
        )
    else:
        reasons.append(f"GRU 1-hour MAE {gru_1h_mae:.2f} <= {MAX_MAE_1H} ✓")

    # Criterion 2: GRU 24-hour MAE
    gru_24h = gru_metrics.get(24) or gru_metrics.get("24") or {}
    gru_24h_mae = gru_24h.get("mae") if isinstance(gru_24h, dict) else None
    if gru_24h_mae is None:
        blocking.append("Missing GRU 24-hour MAE metric")
    elif gru_24h_mae > MAX_MAE_24H:
        blocking.append(
            f"GRU 24-hour MAE {gru_24h_mae:.2f} exceeds ceiling {MAX_MAE_24H}"
        )
    else:
        reasons.append(f"GRU 24-hour MAE {gru_24h_mae:.2f} <= {MAX_MAE_24H} ✓")

    # Criterion 3: improvement over current production
    current = registry.get("current_production")
    if current is not None:
        prod_entry = next(
            (v for v in registry["versions"] if v["version"] == current), None
        )
        if prod_entry and gru_1h_mae is not None:
            prod_gru = prod_entry.get("metrics", {}).get("gru", {})
            prod_1h = prod_gru.get(1) or prod_gru.get("1") or {}
            prod_gru_1h_mae = prod_1h.get("mae") if isinstance(prod_1h, dict) else None
            if prod_gru_1h_mae is not None:
                improvement = (prod_gru_1h_mae - gru_1h_mae) / prod_gru_1h_mae
                if improvement < IMPROVEMENT_THRESHOLD:
                    blocking.append(
                        f"Improvement {improvement*100:.1f}% < required {IMPROVEMENT_THRESHOLD*100:.0f}%"
                    )
                else:
                    reasons.append(
                        f"Improves on production by {improvement*100:.1f}% ✓"
                    )

    eligible = len(blocking) == 0
    return {"eligible": eligible, "reasons": reasons, "blocking": blocking}


def promote(version_tag: str, force: bool = False) -> dict:
    """
    Promote a candidate to production if it meets criteria.
    Copies model files to models/lstm_model.keras and models/gru_model.keras.
    Returns {"promoted": bool, "version": str, "details": dict}.
    """
    evaluation = evaluate_candidate(version_tag)

    if not force and not evaluation["eligible"]:
        return {
            "promoted": False,
            "version": version_tag,
            "details": evaluation,
        }

    registry = _load_registry()
    candidate = next(
        (v for v in registry["versions"] if v["version"] == version_tag), None
    )
    if candidate is None:
        return {"promoted": False, "version": version_tag,
                "details": {"blocking": ["Version not found"]}}

    # Copy model files to production locations
    try:
        import services.model_registry as _self
        shutil.copy2(candidate["lstm_path"], _self.MODEL_DIR / "lstm_model.keras")
        shutil.copy2(candidate["gru_path"],  _self.MODEL_DIR / "gru_model.keras")
        # Only copy scaler to data/ml_ready if it's a real numpy file
        scaler_src = Path(candidate["scaler_path"])
        if scaler_src.exists() and scaler_src.stat().st_size > 100:
            ml_ready = _self.BASE / "data" / "ml_ready"
            ml_ready.mkdir(parents=True, exist_ok=True)
            shutil.copy2(scaler_src, ml_ready / "feature_scaler.npz")
    except Exception as exc:
        return {"promoted": False, "version": version_tag,
                "details": {"blocking": [f"File copy failed: {exc}"]}}

    # Update registry
    candidate["promoted"] = True
    candidate["promotion_reason"] = "force" if force else "criteria_met"
    registry["current_production"] = version_tag
    _save_registry(registry)

    logger.info("Promoted model %s to production", version_tag)
    return {
        "promoted": True,
        "version": version_tag,
        "details": evaluation,
    }


def get_registry() -> dict:
    """Return the full registry (read-only view)."""
    return _load_registry()


def get_current_production() -> Optional[str]:
    """Return the current production version tag, or None."""
    return _load_registry().get("current_production")
