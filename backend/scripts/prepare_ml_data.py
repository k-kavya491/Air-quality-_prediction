
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import MinMaxScaler

df = pd.read_csv(
    "data/timeseries/selected_features.csv",
    parse_dates=["_time"]
)

df = df.sort_values(
    ["_time", "location_key"]
).reset_index(drop=True)

feature_columns = [
    col for col in df.columns
    if col not in ["_time", "location_key"]
]

# Chronological 70/15/15 split
n = len(df)
train_end = int(n * 0.70)
val_end = int(n * 0.85)

train = df.iloc[:train_end].copy()
val = df.iloc[train_end:val_end].copy()
test = df.iloc[val_end:].copy()

# Fit imputer only on training observations
imputer = SimpleImputer(strategy="median")

X_train = imputer.fit_transform(train[feature_columns])
X_val = imputer.transform(val[feature_columns])
X_test = imputer.transform(test[feature_columns])

# Fit scaler only on training observations
scaler = MinMaxScaler()

X_train = scaler.fit_transform(X_train)
X_val = scaler.transform(X_val)
X_test = scaler.transform(X_test)

output_dir = Path("data/ml")
output_dir.mkdir(parents=True, exist_ok=True)

def save_split(original, transformed, filename):
    result = pd.DataFrame(
        transformed,
        columns=feature_columns
    )

    result.insert(
        0, "location_key",
        original["location_key"].to_numpy()
    )
    result.insert(
        0, "_time",
        original["_time"].to_numpy()
    )

    result.to_csv(output_dir / filename, index=False)

save_split(train, X_train, "train.csv")
save_split(val, X_val, "validation.csv")
save_split(test, X_test, "test.csv")

joblib.dump(imputer, output_dir / "imputer.pkl")
joblib.dump(scaler, output_dir / "scaler.pkl")
joblib.dump(feature_columns, output_dir / "features.pkl")

print("\n=== ML DATA PREPARATION ===")
print("Total records:", n)
print("Training records:", len(train))
print("Validation records:", len(val))
print("Testing records:", len(test))
print("Feature count:", len(feature_columns))
print("Missing values after imputation:",
      np.isnan(X_train).sum()
      + np.isnan(X_val).sum()
      + np.isnan(X_test).sum())
print("Saved to:", output_dir)
