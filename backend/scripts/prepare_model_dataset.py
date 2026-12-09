
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "historical"
OUTPUT_DIR = BASE_DIR / "data" / "processed"

CITIES = [
    "visakhapatnam",
    "hyderabad",
    "delhi",
    "mumbai",
    "chennai",
    "bengaluru",
    "kolkata",
]

POLLUTANTS = ["pm25", "pm10", "no2", "o3", "co"]

WEATHER = [
    "temperature_c",
    "humidity_percent",
    "pressure_hpa",
    "wind_speed_kmh",
    "precipitation_mm",
]

AQI_COLUMNS = [
    "aqi_extended_estimate",
    "aqi_training_eligible",
    "aqi_long_gap_flag",
]


def read_hourly_csv(path, columns):
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    df = pd.read_csv(path)

    required = ["timestamp"] + columns
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(
            f"{path.name}: missing columns {missing}"
        )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True,
        errors="coerce",
    )

    df = df.dropna(subset=["timestamp"])
    df = df.sort_values("timestamp")

    if df["timestamp"].duplicated().any():
        raise ValueError(
            f"{path.name}: duplicate timestamps detected"
        )

    return df[required]


def prepare_city(city):
    pollutant_path = (
        DATA_DIR / f"{city}_hourly_pollutants.csv"
    )

    weather_path = (
        DATA_DIR / f"{city}_hourly_weather.csv"
    )

    aqi_path = (
        DATA_DIR / f"{city}_hourly_quality_filtered_aqi.csv"
    )

    pollutants = read_hourly_csv(
        pollutant_path,
        POLLUTANTS,
    )

    weather = read_hourly_csv(
        weather_path,
        WEATHER,
    )

    aqi = read_hourly_csv(
        aqi_path,
        AQI_COLUMNS,
    )

    # Preserve the original pollutant timeline.
    merged = pollutants.merge(
        weather,
        on="timestamp",
        how="left",
        validate="one_to_one",
    )

    merged = merged.merge(
        aqi,
        on="timestamp",
        how="left",
        validate="one_to_one",
    )

    # Ensure numeric columns are correctly parsed.
    for column in POLLUTANTS + WEATHER + [
        "aqi_extended_estimate"
    ]:
        merged[column] = pd.to_numeric(
            merged[column],
            errors="coerce",
        )

    # Do not use an AQI target that failed quality checks.
    eligible = (
        merged["aqi_training_eligible"]
        .astype("string")
        .str.lower()
        .eq("true")
        .fillna(False)
    )

    merged.loc[
        ~eligible,
        "aqi_extended_estimate"
    ] = float("nan")

    # Keep the original eligibility information.
    merged["aqi_training_eligible"] = eligible

    # No future-value interpolation or random splitting here.
    # Missing values remain missing for later model preparation.

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        OUTPUT_DIR / f"{city}_model_dataset.csv"
    )

    merged.to_csv(
        output_path,
        index=False,
    )

    matched_weather = int(
        merged[WEATHER].notna().all(axis=1).sum()
    )

    eligible_aqi = int(
        merged["aqi_extended_estimate"]
        .notna()
        .sum()
    )

    print(f"\n{city.upper()}")
    print("Total rows:", len(merged))
    print("Complete weather rows:", matched_weather)
    print("Eligible AQI rows:", eligible_aqi)
    print("Missing values:")
    print(
        merged[POLLUTANTS + WEATHER]
        .isna()
        .sum()
        .to_string()
    )
    print("Saved:", output_path)

    return len(merged)


def main():
    print("=== MODEL DATASET PREPARATION ===")

    total_rows = 0

    for city in CITIES:
        try:
            total_rows += prepare_city(city)
        except (FileNotFoundError, ValueError) as error:
            print(f"\nFAILED {city}: {error}")

    print("\nTOTAL COMBINED ROWS:", total_rows)
    print("=== PREPARATION COMPLETE ===")


if __name__ == "__main__":
    main()
