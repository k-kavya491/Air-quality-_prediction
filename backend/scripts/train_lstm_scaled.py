
from pathlib import Path
import json
import random

import numpy as np
import tensorflow as tf
from tensorflow.keras.callbacks import EarlyStopping

from ml.lstm_model import build_lstm_model
from ml.training_config import (
    BATCH_SIZE,
    EPOCHS,
    EARLY_STOPPING_PATIENCE,
)

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "ml_ready"
OUTPUT = BASE / "models" / "experiments"
OUTPUT.mkdir(parents=True, exist_ok=True)

random.seed(42)
np.random.seed(42)
tf.random.set_seed(42)


def main():
    X_train = np.load(DATA / "X_train.npy")
    y_train = np.load(DATA / "y_train.npy")
    X_val = np.load(DATA / "X_val.npy")
    y_val = np.load(DATA / "y_val.npy")

    # Fit target scaling on training data only.
    # Each forecast horizon gets its own mean and std.
    target_mean = y_train.mean(axis=0)
    target_std = y_train.std(axis=0)

    target_std = np.where(
        target_std < 1e-8,
        1.0,
        target_std,
    )

    y_train_scaled = (
        y_train - target_mean
    ) / target_std

    y_val_scaled = (
        y_val - target_mean
    ) / target_std

    print("Training sequences:", len(X_train))
    print("Validation sequences:", len(X_val))
    print("Target mean:", target_mean)
    print("Target std:", target_std)

    model = build_lstm_model(
        num_features=X_train.shape[-1]
    )

    callbacks = [
        EarlyStopping(
            monitor="val_loss",
            patience=EARLY_STOPPING_PATIENCE,
            restore_best_weights=True,
        )
    ]

    history = model.fit(
        X_train,
        y_train_scaled,
        validation_data=(X_val, y_val_scaled),
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        callbacks=callbacks,
        shuffle=False,
        verbose=1,
    )

    model_path = OUTPUT / "lstm_scaled_model.keras"
    model.save(model_path)

    np.savez(
        OUTPUT / "lstm_target_scaler.npz",
        mean=target_mean,
        std=target_std,
    )

    history_path = OUTPUT / "lstm_scaled_history.json"

    with open(
        history_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            {
                key: [float(value) for value in values]
                for key, values in history.history.items()
            },
            file,
            indent=2,
        )

    best_epoch = (
        int(np.argmin(history.history["val_loss"])) + 1
    )

    print("\nEXPERIMENT COMPLETED")
    print("Best epoch:", best_epoch)
    print(
        "Best normalized validation MSE:",
        round(min(history.history["val_loss"]), 4),
    )
    print("Model saved:", model_path)


if __name__ == "__main__":
    main()
