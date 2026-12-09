
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Input, LSTM, Dropout, Dense
from tensorflow.keras.optimizers import Adam

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forecast_config import (
    LOOKBACK_HOURS,
    FORECAST_HORIZONS_HOURS,
)

def build_lstm_model(num_features=6):
    model = Sequential([
        Input(shape=(LOOKBACK_HOURS, num_features)),

        LSTM(64, return_sequences=True),
        Dropout(0.2),

        LSTM(32),
        Dropout(0.2),

        Dense(32, activation="relu"),

        Dense(len(FORECAST_HORIZONS_HOURS))
    ])

    model.compile(
        optimizer=Adam(learning_rate=0.001),
        loss="mse",
        metrics=["mae"]
    )

    return model


if __name__ == "__main__":
    model = build_lstm_model()
    model.summary()
