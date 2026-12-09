
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "processed"
OUTPUT = BASE / "data" / "eda"

OUTPUT.mkdir(parents=True, exist_ok=True)

CITIES = [
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
]

AQI = "aqi_extended_estimate"

FEATURES = [
    "pm25",
    "pm10",
    "no2",
    "o3",
    "co",
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]

# CO is included for descriptive analysis only.
# Its unit interpretation is not yet verified.


def analyze_city(city):
    path = DATA / f"{city}_model_dataset.csv"

    df = pd.read_csv(path)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True,
        errors="coerce",
    )

    invalid_timestamps = int(
        df["timestamp"].isna().sum()
    )

    duplicate_timestamps = int(
        df["timestamp"].duplicated().sum()
    )

    df = df.dropna(subset=["timestamp"])
    df = df.sort_values("timestamp")

    for column in FEATURES + [AQI]:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    negative_counts = {
        column: int((df[column] < 0).sum())
        for column in FEATURES
    }

    print(f"\n========== {city.upper()} ==========")
    print("Rows:", len(df))
    print("Invalid timestamps:", invalid_timestamps)
    print("Duplicate timestamps:", duplicate_timestamps)
    print("Negative measurements:", negative_counts)

    print("\nMissing values:")
    print(
        df[FEATURES + [AQI]]
        .isna()
        .sum()
        .to_string()
    )

    print("\nAQI statistics:")
    print(df[AQI].describe().to_string())

    # Save descriptive statistics.
    df[FEATURES + [AQI]].describe().to_csv(
        OUTPUT / f"{city}_statistics.csv"
    )

    # AQI time-series graph.
    fig, ax = plt.subplots(figsize=(12, 4))

    ax.plot(
        df["timestamp"],
        df[AQI],
        linewidth=1,
    )

    ax.set_title(
        f"{city.title()} - Historical AQI Estimates"
    )
    ax.set_xlabel("Timestamp (UTC)")
    ax.set_ylabel("Provisional AQI")
    ax.grid(alpha=0.3)

    fig.autofmt_xdate()
    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"{city}_aqi_trend.png",
        dpi=150,
    )

    plt.close(fig)

    # Correlation analysis.
    correlation = df[
        FEATURES + [AQI]
    ].corr()

    correlation.to_csv(
        OUTPUT / f"{city}_correlations.csv"
    )

    # Correlation heatmap.
    fig, ax = plt.subplots(figsize=(10, 8))

    image = ax.imshow(
        correlation,
        cmap="coolwarm",
        vmin=-1,
        vmax=1,
    )

    labels = correlation.columns.tolist()

    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))

    ax.set_xticklabels(
        labels,
        rotation=75,
        ha="right",
        fontsize=8,
    )

    ax.set_yticklabels(
        labels,
        fontsize=8,
    )

    ax.set_title(
        f"{city.title()} - Feature Correlations"
    )

    fig.colorbar(image, ax=ax)
    fig.tight_layout()

    fig.savefig(
        OUTPUT / f"{city}_correlation.png",
        dpi=150,
    )

    plt.close(fig)

    return {
        "city": city,
        "rows": len(df),
        "invalid_timestamps": invalid_timestamps,
        "duplicate_timestamps": duplicate_timestamps,
        "eligible_aqi": int(df[AQI].notna().sum()),
        "missing_pm25": int(df["pm25"].isna().sum()),
        "missing_pm10": int(df["pm10"].isna().sum()),
        "missing_co": int(df["co"].isna().sum()),
    }


def main():
    print("=== AIRSENSE DAY 1 EDA ===")

    summaries = []

    for city in CITIES:
        try:
            summaries.append(analyze_city(city))
        except (FileNotFoundError, KeyError) as error:
            print(f"FAILED {city}: {error}")

    if summaries:
        summary = pd.DataFrame(summaries)

        summary.to_csv(
            OUTPUT / "data_quality_summary.csv",
            index=False,
        )

        print("\n=== SUMMARY ===")
        print(summary.to_string(index=False))

    print("\nResults saved to:", OUTPUT)


if __name__ == "__main__":
    main()
