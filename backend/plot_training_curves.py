"""
Plot training and validation loss curves for LSTM and GRU models.

Reads the saved history JSON files produced by train_models.py and
generates two output files:
  data/evaluation/plots/training_curves_lstm.png
  data/evaluation/plots/training_curves_gru.png
  data/evaluation/plots/training_curves_comparison.png

Run from the backend directory:
    python plot_training_curves.py
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent
MODELS = BASE / "models"
OUTPUT = BASE / "data" / "evaluation" / "plots"
OUTPUT.mkdir(parents=True, exist_ok=True)


def load_history(name: str) -> dict:
    path = MODELS / f"{name}_history.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def plot_single(name: str, history: dict) -> None:
    """Train vs validation MSE loss and MAE on two subplots."""
    epochs = range(1, len(history["loss"]) + 1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # --- MSE Loss ---
    ax1.plot(epochs, history["loss"], label="Training loss", linewidth=2)
    ax1.plot(epochs, history["val_loss"], label="Validation loss", linewidth=2)
    ax1.set_title(f"{name.upper()} — MSE Loss per Epoch")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("MSE")
    ax1.legend()
    ax1.grid(alpha=0.3)

    # Mark best epoch (lowest val_loss)
    best_epoch = int(min(range(len(history["val_loss"])),
                         key=lambda i: history["val_loss"][i])) + 1
    best_val = min(history["val_loss"])
    ax1.axvline(best_epoch, color="red", linestyle="--", alpha=0.6,
                label=f"Best epoch {best_epoch}")
    ax1.annotate(
        f"  Best: epoch {best_epoch}\n  val_loss={best_val:.1f}",
        xy=(best_epoch, best_val),
        xytext=(best_epoch + max(1, len(epochs) // 10), best_val * 1.05),
        fontsize=8,
        color="red",
    )
    ax1.legend()

    # --- MAE ---
    ax2.plot(epochs, history["mae"], label="Training MAE", linewidth=2)
    ax2.plot(epochs, history["val_mae"], label="Validation MAE", linewidth=2)
    ax2.set_title(f"{name.upper()} — MAE per Epoch")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("MAE (AQI units)")
    ax2.legend()
    ax2.grid(alpha=0.3)

    fig.suptitle(
        f"{name.upper()} Training History  "
        f"({len(epochs)} epochs, early stopping patience=7)",
        fontsize=13,
    )
    fig.tight_layout()

    out = OUTPUT / f"training_curves_{name.lower()}.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved: {out}")


def plot_comparison(lstm_history: dict, gru_history: dict) -> None:
    """Side-by-side validation loss comparison on a single figure."""
    fig, ax = plt.subplots(figsize=(12, 5))

    lstm_epochs = range(1, len(lstm_history["val_loss"]) + 1)
    gru_epochs = range(1, len(gru_history["val_loss"]) + 1)

    ax.plot(lstm_epochs, lstm_history["val_loss"],
            label="LSTM val loss", linewidth=2)
    ax.plot(gru_epochs, gru_history["val_loss"],
            label="GRU val loss", linewidth=2)

    # Mark best epochs
    lstm_best_ep = int(min(range(len(lstm_history["val_loss"])),
                           key=lambda i: lstm_history["val_loss"][i])) + 1
    gru_best_ep = int(min(range(len(gru_history["val_loss"])),
                          key=lambda i: gru_history["val_loss"][i])) + 1

    ax.axvline(lstm_best_ep, color="tab:blue", linestyle="--", alpha=0.5,
               label=f"LSTM best epoch {lstm_best_ep}")
    ax.axvline(gru_best_ep, color="tab:orange", linestyle="--", alpha=0.5,
               label=f"GRU best epoch {gru_best_ep}")

    ax.set_title("LSTM vs GRU — Validation MSE Loss Comparison")
    ax.set_xlabel("Epoch")
    ax.set_ylabel("Validation MSE Loss")
    ax.legend()
    ax.grid(alpha=0.3)

    fig.tight_layout()
    out = OUTPUT / "training_curves_comparison.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved: {out}")


def main() -> None:
    lstm_history = load_history("lstm")
    gru_history = load_history("gru")

    plot_single("lstm", lstm_history)
    plot_single("gru", gru_history)
    plot_comparison(lstm_history, gru_history)

    # Print summary table
    print("\n=== TRAINING SUMMARY ===")
    for name, hist in [("LSTM", lstm_history), ("GRU", gru_history)]:
        best_idx = min(range(len(hist["val_loss"])),
                       key=lambda i: hist["val_loss"][i])
        print(
            f"{name:4s}  epochs_trained={len(hist['loss']):3d}  "
            f"best_epoch={best_idx + 1:3d}  "
            f"best_val_loss={hist['val_loss'][best_idx]:8.2f}  "
            f"best_val_mae={hist['val_mae'][best_idx]:6.2f}"
        )


if __name__ == "__main__":
    main()
