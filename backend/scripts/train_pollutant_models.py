
from pathlib import Path
import json
import numpy as np
import tensorflow as tf
from tensorflow.keras import Sequential
from tensorflow.keras.layers import (
    Input, LSTM, GRU, Dense, Dropout
)
from tensorflow.keras.callbacks import (
    EarlyStopping, ModelCheckpoint
)

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "data" / "ml_ready_pollutants"
MODEL_DIR = BASE / "models" / "experiments" / "pollutants"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

tf.keras.utils.set_random_seed(42)

X_train = np.load(DATA_DIR / "X_train.npy")
y_train = np.load(DATA_DIR / "y_train.npy")
X_val = np.load(DATA_DIR / "X_val.npy")
y_val = np.load(DATA_DIR / "y_val.npy")

assert X_train.shape[1:] == (24, 14)
assert y_train.shape[1] == 4

# Fit target normalization using training targets only.
target_mean = y_train.mean(axis=0)
target_std = y_train.std(axis=0)
target_std[target_std < 1e-8] = 1.0

y_train_scaled = (
    y_train - target_mean
) / target_std

y_val_scaled = (
    y_val - target_mean
) / target_std

np.savez(
    MODEL_DIR / "target_scaler.npz",
    mean=target_mean,
    std=target_std,
)

def build_model(kind):
    layer = LSTM if kind == "lstm" else GRU

    model = Sequential([
        Input(shape=(24, 14)),
        layer(64, return_sequences=True),
        Dropout(0.2),
        layer(32),
        Dropout(0.2),
        Dense(32, activation="relu"),
        Dense(4),
    ])

    model.compile(
        optimizer=tf.keras.optimizers.Adam(
            learning_rate=0.001
        ),
        loss="mse",
        metrics=["mae"],
    )

    return model


for kind in ["lstm", "gru"]:
    print(f"\nTRAINING {kind.upper()}")

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(42)

    model = build_model(kind)

    model_path = MODEL_DIR / f"{kind}_model.keras"

    callbacks = [
        EarlyStopping(
            monitor="val_loss",
            patience=7,
            restore_best_weights=True,
        ),
        ModelCheckpoint(
            filepath=str(model_path),
            monitor="val_loss",
            save_best_only=True,
        ),
    ]

    history = model.fit(
        X_train,
        y_train_scaled,
        validation_data=(X_val, y_val_scaled),
        epochs=50,
        batch_size=16,
        callbacks=callbacks,
        verbose=1,
        shuffle=False,
    )

    with open(
        MODEL_DIR / f"{kind}_history.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            {
                key: [float(v) for v in values]
                for key, values in history.history.items()
            },
            file,
            indent=2,
        )

    print(
        f"{kind.upper()} best validation loss:",
        round(min(history.history["val_loss"]), 5)
    )

    print("Saved:", model_path)

print("\nBoth enhanced models trained.")
