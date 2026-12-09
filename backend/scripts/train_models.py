
from pathlib import Path
import json
import random

import numpy as np
import tensorflow as tf

from tensorflow.keras.callbacks import EarlyStopping
from ml.lstm_model import build_lstm_model
from ml.gru_model import build_gru_model
from ml.training_config import (
    BATCH_SIZE,
    EPOCHS,
    EARLY_STOPPING_PATIENCE,
)

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "ml_ready"
OUTPUT = BASE / "models"
OUTPUT.mkdir(parents=True, exist_ok=True)

random.seed(42)
np.random.seed(42)
tf.random.set_seed(42)


def load_data():
    X_train = np.load(DATA / "X_train.npy")
    y_train = np.load(DATA / "y_train.npy")
    X_val = np.load(DATA / "X_val.npy")
    y_val = np.load(DATA / "y_val.npy")

    assert X_train.shape[1:] == (24, 6)
    assert X_val.shape[1:] == (24, 6)
    assert y_train.shape[1] == 4
    assert y_val.shape[1] == 4

    for name, array in [
        ("X_train", X_train),
        ("y_train", y_train),
        ("X_val", X_val),
        ("y_val", y_val),
    ]:
        if not np.isfinite(array).all():
            raise ValueError(f"{name} contains NaN or infinity")

    print("TRAIN:", X_train.shape, y_train.shape)
    print("VAL:", X_val.shape, y_val.shape)

    return X_train, y_train, X_val, y_val


def train_model(name, builder, X_train, y_train, X_val, y_val):
    print(f"\n========== TRAINING {name} ==========")

    tf.keras.backend.clear_session()
    model = builder(num_features=X_train.shape[-1])

    callbacks = [
        EarlyStopping(
            monitor="val_loss",
            patience=EARLY_STOPPING_PATIENCE,
            restore_best_weights=True,
        )
    ]

    history = model.fit(
        X_train,
        y_train,
        validation_data=(X_val, y_val),
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        callbacks=callbacks,
        shuffle=False,
        verbose=1,
    )

    model.save(OUTPUT / f"{name.lower()}_model.keras")

    history_data = {
        key: [float(value) for value in values]
        for key, values in history.history.items()
    }

    with open(
        OUTPUT / f"{name.lower()}_history.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(history_data, file, indent=2)

    best_epoch = int(np.argmin(history.history["val_loss"])) + 1
    best_loss = float(np.min(history.history["val_loss"]))

    print(f"\n{name} training completed")
    print("Best epoch:", best_epoch)
    print("Best validation MSE:", round(best_loss, 4))

    return best_loss


def main():
    X_train, y_train, X_val, y_val = load_data()

    results = {}

    results["LSTM"] = train_model(
        "LSTM",
        build_lstm_model,
        X_train,
        y_train,
        X_val,
        y_val,
    )

    results["GRU"] = train_model(
        "GRU",
        build_gru_model,
        X_train,
        y_train,
        X_val,
        y_val,
    )

    print("\n========== VALIDATION RESULTS ==========")

    for name, loss in results.items():
        print(f"{name}: MSE = {loss:.4f}")

    print("\nModels saved to:", OUTPUT)


if __name__ == "__main__":
    main()
