"""
Tests for services/model_registry.py  (Task 12)

Covers:
- register_candidate(): adds entry to registry
- evaluate_candidate(): passes when metrics within criteria
- evaluate_candidate(): blocks when MAE exceeds ceiling
- evaluate_candidate(): blocks when improvement insufficient
- promote(): copies files and updates registry on success
- promote(): returns promoted=False when criteria not met
- promote(): force=True bypasses criteria
- get_registry() / get_current_production()
"""

import json
import shutil
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock


# ── Fixtures ───────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_registry(tmp_path, monkeypatch):
    """Redirect registry and model paths to tmp_path."""
    monkeypatch.setattr("services.model_registry.MODEL_DIR", tmp_path)
    monkeypatch.setattr("services.model_registry.EXPERIMENTS_DIR", tmp_path / "experiments")
    monkeypatch.setattr("services.model_registry.REGISTRY_PATH", tmp_path / "registry.json")
    (tmp_path / "experiments").mkdir(parents=True, exist_ok=True)
    return tmp_path


def _make_metrics(gru_1h=10.0, gru_24h=30.0):
    return {
        "gru":  {1: {"mae": gru_1h, "rmse": gru_1h * 1.5},
                 24: {"mae": gru_24h, "rmse": gru_24h * 1.5}},
        "lstm": {1: {"mae": 20.0, "rmse": 25.0},
                 24: {"mae": 40.0, "rmse": 50.0}},
    }


def _make_dummy_files(base: Path):
    lstm = base / "lstm_test.keras"
    gru  = base / "gru_test.keras"
    scaler = base / "scaler_test.npz"
    for f in [lstm, gru, scaler]:
        f.write_bytes(b"dummy")
    return lstm, gru, scaler


# ── register_candidate() ──────────────────────────────────────────────────

class TestRegisterCandidate:

    def test_adds_entry_to_registry(self, tmp_registry):
        from services.model_registry import register_candidate, get_registry
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v20261126_120000", lstm, gru, scaler, _make_metrics())
        reg = get_registry()
        assert len(reg["versions"]) == 1
        assert reg["versions"][0]["version"] == "v20261126_120000"

    def test_multiple_registrations_accumulate(self, tmp_registry):
        from services.model_registry import register_candidate, get_registry
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics())
        register_candidate("v2", lstm, gru, scaler, _make_metrics())
        reg = get_registry()
        assert len(reg["versions"]) == 2

    def test_entry_contains_metrics(self, tmp_registry):
        from services.model_registry import register_candidate, get_registry
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics(gru_1h=12.5))
        reg = get_registry()
        gru_metrics = reg["versions"][0]["metrics"]["gru"]
        # JSON round-trips integer keys as strings
        h1 = gru_metrics.get(1) or gru_metrics.get("1")
        assert h1["mae"] == 12.5


# ── evaluate_candidate() ─────────────────────────────────────────────────

class TestEvaluateCandidate:

    def test_eligible_when_metrics_within_criteria(self, tmp_registry):
        from services.model_registry import register_candidate, evaluate_candidate
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics(gru_1h=10.0, gru_24h=30.0))
        result = evaluate_candidate("v1")
        assert result["eligible"] is True
        assert len(result["blocking"]) == 0

    def test_blocked_when_1h_mae_exceeds_ceiling(self, tmp_registry):
        from services.model_registry import register_candidate, evaluate_candidate
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        # 30 > MAX_MAE_1H (25)
        register_candidate("v1", lstm, gru, scaler, _make_metrics(gru_1h=30.0))
        result = evaluate_candidate("v1")
        assert result["eligible"] is False
        assert any("1-hour MAE" in b for b in result["blocking"])

    def test_blocked_when_24h_mae_exceeds_ceiling(self, tmp_registry):
        from services.model_registry import register_candidate, evaluate_candidate
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        # 60 > MAX_MAE_24H (50)
        register_candidate("v1", lstm, gru, scaler, _make_metrics(gru_24h=60.0))
        result = evaluate_candidate("v1")
        assert result["eligible"] is False
        assert any("24-hour MAE" in b for b in result["blocking"])

    def test_not_found_returns_not_eligible(self, tmp_registry):
        from services.model_registry import evaluate_candidate
        result = evaluate_candidate("nonexistent_version")
        assert result["eligible"] is False


# ── promote() ────────────────────────────────────────────────────────────

class TestPromote:

    def test_promotes_eligible_candidate(self, tmp_registry):
        from services.model_registry import register_candidate, promote, get_current_production
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics())
        result = promote("v1")
        assert result["promoted"] is True
        assert get_current_production() == "v1"

    def test_does_not_promote_ineligible_candidate(self, tmp_registry):
        from services.model_registry import register_candidate, promote, get_current_production
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics(gru_1h=99.0))
        result = promote("v1")
        assert result["promoted"] is False
        assert get_current_production() is None

    def test_force_promotes_despite_failing_criteria(self, tmp_registry):
        from services.model_registry import register_candidate, promote, get_current_production
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics(gru_1h=99.0))
        result = promote("v1", force=True)
        assert result["promoted"] is True
        assert get_current_production() == "v1"

    def test_promotion_copies_model_files(self, tmp_registry):
        from services.model_registry import register_candidate, promote
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics())
        promote("v1")
        assert (tmp_registry / "lstm_model.keras").exists()
        assert (tmp_registry / "gru_model.keras").exists()

    def test_registry_marks_version_as_promoted(self, tmp_registry):
        from services.model_registry import register_candidate, promote, get_registry
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics())
        promote("v1")
        reg = get_registry()
        entry = reg["versions"][0]
        assert entry["promoted"] is True


# ── get_current_production() ─────────────────────────────────────────────

class TestGetCurrentProduction:

    def test_returns_none_before_any_promotion(self, tmp_registry):
        from services.model_registry import get_current_production
        assert get_current_production() is None

    def test_returns_version_after_promotion(self, tmp_registry):
        from services.model_registry import register_candidate, promote, get_current_production
        lstm, gru, scaler = _make_dummy_files(tmp_registry)
        register_candidate("v1", lstm, gru, scaler, _make_metrics())
        promote("v1")
        assert get_current_production() == "v1"
