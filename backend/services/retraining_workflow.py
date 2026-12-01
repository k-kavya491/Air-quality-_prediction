"""
Weekly model retraining workflow (Task 11).

Orchestrates:
  1. Collect new environmental readings from InfluxDB (last 7 days)
  2. Merge with existing city CSV datasets
  3. Clean and validate the merged dataset
  4. Rebuild training/validation/test sequences
  5. Retrain GRU model (primary) and LSTM model
  6. Evaluate on test sequences
  7. Register candidate in model registry
  8. Auto-promote if criteria are met

This module is designed to be called:
  - Manually: python -m services.retraining_workflow
  - Scheduled: via APScheduler (services/schedular.py)
  - API: POST /api/admin/retrain (future endpoint)

All operations are idempotent — running twice with the same data
produces the same output.
"""
from __future__ import annotations

import logging
import random
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"
PROCESSED_DIR = DATA_DIR / "processed"
ML_READY_DIR = DATA_DIR / "ml_ready"
EXPERIMENTS_DIR = BASE / "models" / "experiments"

LOOKBACK_HOURS = 24
FORECAST_HORIZONS = [1, 3, 6, 24]
MODEL_FEATURES = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]
TARGET_COLUMN = "aqi_extended_estimate"

TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
# test = remaining 0.15

BATCH_SIZE = 16
EPOCHS = 50
EARLY_STOPPING_PATIENCE = 7
LEARNING_RATE = 0.001


# ── Step 1: Collect new readings ───────────────────────────────────────────

def collect_new_readings(city_key: str, days: int = 7) -> pd.DataFrame:
    """
    Query InfluxDB for the last `days` days of environmental_readings
    for the given city. Returns a DataFrame with MODEL_FEATURES columns
    indexed by hourly timestamps, or an empty DataFrame if unavailable.
    """
    try:
        from services.forecast_service import (
            _query_city_readings,
            _pivot_and_convert,
        )
        from core.config import settings

        raw = _query_city_readings.__wrapped__(city_key) \
            if hasattr(_query_city_readings, "__wrapped__") \
            else _query_city_readings(city_key)

        if raw.empty:
            logger.info("No new InfluxDB readings for %s", city_key)
            return pd.DataFrame()

        hourly = _pivot_and_convert(raw)
        hourly = hourly.rename(columns={"hour": "timestamp"})
        return hourly

    except Exception as exc:
        logger.warning("InfluxDB collection failed for %s: %s", city_key, exc)
        return pd.DataFrame()


# ── Step 2: Merge with existing dataset ───────────────────────────────────

def merge_datasets(city_key: str, new_df: pd.DataFrame) -> pd.DataFrame:
    """
    Load existing city CSV, append new rows, deduplicate by timestamp.
    Returns merged DataFrame.
    """
    csv_path = PROCESSED_DIR / f"{city_key}_model_dataset.csv"

    if csv_path.exists():
        existing = pd.read_csv(csv_path)
        existing["timestamp"] = pd.to_datetime(existing["timestamp"], utc=True)
    else:
        existing = pd.DataFrame()

    if new_df.empty:
        return existing

    new_df = new_df.copy()
    new_df["timestamp"] = pd.to_datetime(new_df["timestamp"], utc=True)

    if not existing.empty:
        combined = pd.concat([existing, new_df], ignore_index=True)
    else:
        combined = new_df

    combined = combined.drop_duplicates(subset=["timestamp"])
    combined = combined.sort_values("timestamp").reset_index(drop=True)
    return combined


# ── Step 3: Clean and validate ─────────────────────────────────────────────

def clean_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """
    Drop rows with missing required features.
    Forward-fill gaps up to 2 hours.
    Clip AQI to [0, 500].
    """
    if df.empty:
        return df

    df = df.copy()

    # Clip AQI
    if "aqi_extended_estimate" in df.columns:
        df["aqi_extended_estimate"] = df["aqi_extended_estimate"].clip(0, 500)

    # Forward-fill short gaps (max 2 consecutive)
    feature_cols = [c for c in MODEL_FEATURES if c in df.columns]
    df[feature_cols] = df[feature_cols].fillna(method="ffill", limit=2)

    # Drop rows still missing required features
    df = df.dropna(subset=feature_cols)
    return df


# ── Step 4: Build sequences ────────────────────────────────────────────────

def build_sequences(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """
    Build overlapping (X, y) sequence pairs from the cleaned DataFrame.
    X shape: (N, LOOKBACK_HOURS, n_features)
    y shape: (N, len(FORECAST_HORIZONS))
    """
    feature_cols = [c for c in MODEL_FEATURES if c in df.columns]
    values = df[feature_cols].to_numpy(dtype=np.float32)
    aqi_idx = feature_cols.index(TARGET_COLUMN) if TARGET_COLUMN in feature_cols else 0

    max_horizon = max(FORECAST_HORIZONS)
    X_list, y_list = [], []

    for i in range(LOOKBACK_HOURS, len(values) - max_horizon + 1):
        X_list.append(values[i - LOOKBACK_HOURS:i])
        y_list.append([values[i + h - 1, aqi_idx] for h in FORECAST_HORIZONS])

    if not X_list:
        return np.array([]), np.array([])

    return np.array(X_list, dtype=np.float32), np.array(y_list, dtype=np.float32)


# ── Step 5: Train models ───────────────────────────────────────────────────

def _train_model(model, X_train, y_train_scaled, X_val, y_val_scaled,
                 version_tag: str, model_name: str) -> dict:
    """Train a single model and return training history."""
    import tensorflow as tf
    from tensorflow.keras.callbacks import EarlyStopping

    callbacks = [
        EarlyStopping(
            monitor="val_loss",
            patience=EARLY_STOPPING_PATIENCE,
            restore_best_weights=True,
        )
    ]
    history = model.fit(
        X_train, y_train_scaled,
        validation_data=(X_val, y_val_scaled),
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        callbacks=callbacks,
        shuffle=False,
        verbose=0,
    )
    best_epoch = int(np.argmin(history.history["val_loss"])) + 1
    best_val_loss = float(min(history.history["val_loss"]))
    logger.info("%s trained %d epochs, best val_loss=%.4f",
                model_name, best_epoch, best_val_loss)
    return {"epochs_run": best_epoch, "best_val_loss": best_val_loss}


# ── Step 6: Evaluate ───────────────────────────────────────────────────────

def evaluate_model(model, X_test: np.ndarray, y_test: np.ndarray,
                   mean: np.ndarray, std: np.ndarray) -> dict:
    """
    Evaluate model on test set. Returns {horizon: {mae, rmse}} per horizon.
    """
    preds_scaled = model.predict(X_test, verbose=0)
    # Inverse-scale: predictions are in target-scaled space
    # y_test is in original AQI scale
    # preds are scaled by target std/mean, so inverse:
    preds = preds_scaled * std + mean

    metrics = {}
    for i, h in enumerate(FORECAST_HORIZONS):
        actual = y_test[:, i]
        predicted = preds[:, i]
        mae = float(np.mean(np.abs(actual - predicted)))
        rmse = float(np.sqrt(np.mean((actual - predicted) ** 2)))
        metrics[h] = {"mae": round(mae, 3), "rmse": round(rmse, 3)}
    return metrics


# ── Main workflow ──────────────────────────────────────────────────────────

def run_retraining(
    city_key: str = "visakhapatnam",
    force_promote: bool = False,
    dry_run: bool = False,
) -> dict:
    """
    Run the full weekly retraining workflow.

    Returns a summary dict with keys:
        version, city, rows_collected, rows_after_merge,
        sequences_built, train_metrics, eval_metrics,
        registration, promotion
    """
    import tensorflow as tf
    from ml.lstm_model import build_lstm_model
    from ml.gru_model import build_gru_model
    from services.model_registry import register_candidate, promote

    version_tag = datetime.now(timezone.utc).strftime("v%Y%m%d_%H%M%S")
    summary: dict = {"version": version_tag, "city": city_key}

    logger.info("=== Retraining workflow started: %s ===", version_tag)

    # Seed for reproducibility
    random.seed(42); np.random.seed(42); tf.random.set_seed(42)

    # Step 1: Collect
    new_df = collect_new_readings(city_key)
    summary["rows_collected"] = len(new_df)

    # Step 2: Merge
    merged = merge_datasets(city_key, new_df)
    summary["rows_after_merge"] = len(merged)

    if len(merged) < LOOKBACK_HOURS + max(FORECAST_HORIZONS) + 10:
        summary["error"] = "Insufficient data for training"
        return summary

    # Step 3: Clean
    cleaned = clean_dataset(merged)

    # Step 4: Build sequences
    X, y = build_sequences(cleaned)
    if len(X) == 0:
        summary["error"] = "No sequences could be built"
        return summary
    summary["sequences_built"] = len(X)

    # Chronological split
    n = len(X)
    n_train = int(n * TRAIN_RATIO)
    n_val = int(n * VAL_RATIO)
    X_train, y_train = X[:n_train], y[:n_train]
    X_val,   y_val   = X[n_train:n_train+n_val], y[n_train:n_train+n_val]
    X_test,  y_test  = X[n_train+n_val:], y[n_train+n_val:]

    # Fit scaler on training targets
    target_mean = y_train.mean(axis=0)
    target_std  = np.where(y_train.std(axis=0) < 1e-8, 1.0, y_train.std(axis=0))
    y_train_s = (y_train - target_mean) / target_std
    y_val_s   = (y_val   - target_mean) / target_std

    # Fit feature scaler on X_train
    feat_mean = X_train.reshape(-1, X_train.shape[-1]).mean(axis=0)
    feat_std  = X_train.reshape(-1, X_train.shape[-1]).std(axis=0)
    feat_std  = np.where(feat_std < 1e-8, 1.0, feat_std)
    X_train_s = (X_train - feat_mean) / feat_std
    X_val_s   = (X_val   - feat_mean) / feat_std
    X_test_s  = (X_test  - feat_mean) / feat_std

    if dry_run:
        summary["dry_run"] = True
        summary["note"] = "Dry run — skipping actual training"
        return summary

    # Step 5: Train
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    lstm_path = EXPERIMENTS_DIR / f"lstm_{version_tag}.keras"
    gru_path  = EXPERIMENTS_DIR / f"gru_{version_tag}.keras"
    scaler_path = EXPERIMENTS_DIR / f"scaler_{version_tag}.npz"

    lstm_model = build_lstm_model(num_features=X_train.shape[-1])
    gru_model  = build_gru_model(num_features=X_train.shape[-1])

    lstm_hist = _train_model(lstm_model, X_train_s, y_train_s, X_val_s, y_val_s, version_tag, "LSTM")
    gru_hist  = _train_model(gru_model,  X_train_s, y_train_s, X_val_s, y_val_s, version_tag, "GRU")
    summary["train_metrics"] = {"lstm": lstm_hist, "gru": gru_hist}

    # Save experiment files
    lstm_model.save(lstm_path)
    gru_model.save(gru_path)
    np.savez(
        scaler_path,
        features=np.array(MODEL_FEATURES),
        horizons=np.array(FORECAST_HORIZONS),
        mean=feat_mean, std=feat_std,
    )

    # Step 6: Evaluate
    lstm_metrics = evaluate_model(lstm_model, X_test_s, y_test, target_mean, target_std)
    gru_metrics  = evaluate_model(gru_model,  X_test_s, y_test, target_mean, target_std)
    summary["eval_metrics"] = {"lstm": lstm_metrics, "gru": gru_metrics}

    # Step 7: Register
    reg = register_candidate(
        version_tag,
        lstm_path=lstm_path,
        gru_path=gru_path,
        scaler_path=scaler_path,
        metrics={"lstm": lstm_metrics, "gru": gru_metrics},
    )
    summary["registration"] = {"version": version_tag, "registered": True}

    # Step 8: Promote if criteria met
    result = promote(version_tag, force=force_promote)
    summary["promotion"] = result

    logger.info("=== Retraining workflow complete: %s ===", version_tag)
    return summary


if __name__ == "__main__":
    import sys
    city = sys.argv[1] if len(sys.argv) > 1 else "visakhapatnam"
    result = run_retraining(city_key=city)
    import json
    print(json.dumps(result, indent=2, default=str))
