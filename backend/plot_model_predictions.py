
from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


BASE = Path(__file__).resolve().parent

INPUT = BASE / "data" / "evaluation" / "actual_vs_predicted.csv"
OUTPUT = BASE / "data" / "evaluation" / "plots"

OUTPUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT)

HORIZONS = [1, 3, 6, 24]


for horizon in HORIZONS:
    actual = df[f"actual_{horizon}h"]
    lstm = df[f"lstm_{horizon}h"]
    gru = df[f"gru_{horizon}h"]
    baseline = df[f"baseline_{horizon}h"]

    fig, ax = plt.subplots(figsize=(12, 5))

    ax.plot(actual, label="Actual AQI", linewidth=2)
    ax.plot(lstm, label="LSTM Prediction", alpha=0.8)
    ax.plot(gru, label="GRU Prediction", alpha=0.8)
    ax.plot(
        baseline,
        label="Persistence Baseline",
        linestyle="--",
        alpha=0.8,
    )

    ax.set_title(
        f"AirSense - {horizon}-Hour AQI Prediction Comparison"
    )

    ax.set_xlabel("Test sequence index")
    ax.set_ylabel("Provisional AQI")
    ax.legend()
    ax.grid(alpha=0.3)

    fig.tight_layout()

    filename = OUTPUT / f"prediction_{horizon}h.png"

    fig.savefig(filename, dpi=150)
    plt.close(fig)

    print("Saved:", filename)


print("\nAll prediction graphs generated successfully.")
