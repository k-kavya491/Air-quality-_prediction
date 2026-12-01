
# AirSense Milestone 2 forecasting requirements

FORECAST_HORIZONS_HOURS = [1, 3, 6, 24]

TARGET_COLUMN = "aqi"

TIMESTAMP_COLUMN = "_time"

LOCATION_COLUMN = "location_key"

# Intended forecasting frequency
FORECAST_FREQUENCY = "1h"

# Initial proposed historical input window.
# This may change after evaluating data availability.
LOOKBACK_HOURS = 24

# Dataset split proportions
TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15
TEST_RATIO = 0.15

# Future labels must be aligned using timestamps,
# not simply the next N rows.
TARGET_ALIGNMENT = "timestamp_based"
