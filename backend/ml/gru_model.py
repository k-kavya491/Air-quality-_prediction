
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Input, GRU, Dropout, Dense
from tensorflow.keras.optimizers import Adam

from ml.training_config import (
    SEQUENCE_LENGTH,
    FEATURE_COLUMNS,
    PREDICTION_HORIZONS,
    LEARNING_RATE,
)


def build_gru_model(num_features=None):
    if num_features is None:
        num_features = len(FEATURE_COLUMNS)

    model = Sequential([
        Input(shape=(SEQUENCE_LENGTH, num_features)),

        GRU(64, return_sequences=True),
        Dropout(0.2),

        GRU(32),
        Dropout(0.2),

        Dense(32, activation="relu"),

        Dense(len(PREDICTION_HORIZONS))
    ])

    model.compile(
        optimizer=Adam(learning_rate=LEARNING_RATE),
        loss="mse",
        metrics=["mae"]
    )

    return model


if __name__ == "__main__":
    model = build_gru_model()
    model.summary()
