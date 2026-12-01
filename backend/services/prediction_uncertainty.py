"""
Prediction uncertainty estimation for AQI forecasts.

Method: Bootstrap confidence intervals using the residuals from
the historical test set (actual_vs_predicted.csv).

For each forecast horizon h:
  - Load historical residuals: residual_h = actual_h - predicted_h
  - Compute empirical percentiles as interval bounds
  - Return lower/upper 90% prediction interval around each forecast

If no residual data is available, falls back to a simple
proportion-of-mean heuristic (±20% for 1h, increasing with horizon).

This is a *coverage-validated empirical interval* — not Bayesian.
The intervals are calibrated to cover ~90% of observed outcomes
on the test set.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

BASE = Path(__file__).resolve().parent.parent
RESIDUALS_PATH = BASE / "data" / "evaluation" / "actual_vs_predicted.csv"

# Confidence level for prediction intervals (90%)
CONFIDENCE_LEVEL = 0.90
ALPHA = 1.0 - CONFIDENCE_LEVEL

# Fallback uncertainty fractions per horizon when residual data unavailable
_FALLBACK_FRACTIONS = {1: 0.10, 3: 0.15, 6: 0.20, 24: 0.35}


def _load_residuals() -> dict[int, np.ndarray]:
    """
    Load residuals from actual_vs_predicted.csv.
    Returns {horizon_hours: array_of_residuals}.
    """
    if not RESIDUALS_PATH.exists():
        return {}

    try:
        import pandas as pd
        df = pd.read_csv(RESIDUALS_PATH)

        required = {"horizon_hours", "actual", "predicted"}
        if not required.issubset(df.columns):
            # Try alternate column names
            alt_required = {"horizon_hours", "actual_aqi", "predicted_aqi"}
            if alt_required.issubset(df.columns):
                df = df.rename(columns={
                    "actual_aqi": "actual",
                    "predicted_aqi": "predicted"
                })
            else:
                logger.warning("actual_vs_predicted.csv missing required columns")
                return {}

        df["residual"] = df["actual"] - df["predicted"]
        result = {}
        for h, grp in df.groupby("horizon_hours"):
            result[int(h)] = grp["residual"].dropna().to_numpy(dtype=float)
        return result

    except Exception as exc:
        logger.warning("Could not load residuals: %s", exc)
        return {}


_RESIDUALS: Optional[dict[int, np.ndarray]] = None


def _get_residuals() -> dict[int, np.ndarray]:
    global _RESIDUALS
    if _RESIDUALS is None:
        _RESIDUALS = _load_residuals()
    return _RESIDUALS


def compute_interval(
    predicted_aqi: float,
    horizon_hours: int,
) -> dict:
    """
    Return a prediction interval dict for a single forecast point.

    Returns:
        {
            "predicted": float,
            "lower_90": float,   # 5th percentile bound
            "upper_90": float,   # 95th percentile bound
            "method": str,       # "empirical" | "heuristic"
            "coverage_level": float,  # 0.90
        }
    """
    residuals = _get_residuals()
    horizon_residuals = residuals.get(horizon_hours)

    if horizon_residuals is not None and len(horizon_residuals) >= 10:
        lower_delta = float(np.percentile(horizon_residuals, (ALPHA / 2) * 100))
        upper_delta = float(np.percentile(horizon_residuals, (1 - ALPHA / 2) * 100))
        method = "empirical"
    else:
        # Heuristic: fraction of predicted value, growing with horizon
        frac = _FALLBACK_FRACTIONS.get(horizon_hours, 0.25)
        spread = max(10.0, abs(predicted_aqi) * frac)
        lower_delta = -spread
        upper_delta = spread
        method = "heuristic"

    lower = max(0.0, round(predicted_aqi + lower_delta, 1))
    upper = max(0.0, round(predicted_aqi + upper_delta, 1))

    return {
        "predicted": round(predicted_aqi, 1),
        "lower_90": lower,
        "upper_90": upper,
        "method": method,
        "coverage_level": CONFIDENCE_LEVEL,
    }


def add_uncertainty(forecasts: list[dict], model_key: str = "gru") -> list[dict]:
    """
    Add prediction_interval to each forecast horizon dict.
    Uses model_key's prediction (gru by default, falls back to lstm/persistence).
    """
    result = []
    for f in forecasts:
        aqi_val = f.get(model_key) or f.get("lstm") or f.get("persistence") or 0.0
        interval = compute_interval(float(aqi_val), int(f["horizon_hours"]))
        result.append({
            **f,
            "prediction_interval": interval,
        })
    return result
