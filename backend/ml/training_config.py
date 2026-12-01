
from forecast_config import (
    LOOKBACK_HOURS,
    FORECAST_HORIZONS_HOURS,
)

# Input sequence requirements
SEQUENCE_LENGTH = LOOKBACK_HOURS

# Must match prepare_training_sequences.py
# in the same order
FEATURE_COLUMNS = [
    "aqi_extended_estimate",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]

TARGET_COLUMN = "aqi_extended_estimate"

# Future prediction horizons
PREDICTION_HORIZONS = FORECAST_HORIZONS_HOURS

# Training parameters
BATCH_SIZE = 16
EPOCHS = 50
LEARNING_RATE = 0.001

# Early stopping
EARLY_STOPPING_PATIENCE = 7

# Chronological data splitting
TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15
TEST_RATIO = 0.15

if __name__ == "__main__":
    print("=== TRAINING CONFIGURATION ===")
    print("Sequence length:", SEQUENCE_LENGTH)
    print("Number of features:", len(FEATURE_COLUMNS))
    print("Features:", FEATURE_COLUMNS)
    print("Prediction horizons:", PREDICTION_HORIZONS)
    print("Batch size:", BATCH_SIZE)
    print("Epochs:", EPOCHS)
    print("Learning rate:", LEARNING_RATE)
    print("Early stopping patience:", EARLY_STOPPING_PATIENCE)
