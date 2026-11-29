
import sys
from pathlib import Path

import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from preprocessing import prepare_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"

# Only actual predictive inputs.
# Data-quality audit flags are deliberately excluded.
BASE_FEATURES = [
    "age",
    "gender",
    "height",
    "weight",
    "ap_hi",
    "ap_lo",
    "cholesterol",
    "gluc",
    "smoke",
    "alco",
    "active",
]


def create_features(df: pd.DataFrame):
    """
    Create model-ready feature columns.

    Returns:
        X: Model features
        y: Target
        audit_df: Cleaned data with quality flags
    """

    X, y, audit_df = prepare_dataset(df)

    # Keep only actual predictive features.
    X = X[BASE_FEATURES].copy()

    # BMI = weight (kg) / height (m)^2
    height_m = X["height"] / 100

    X["bmi"] = X["weight"] / (height_m ** 2)

    # Pulse pressure = systolic BP - diastolic BP
    X["pulse_pressure"] = X["ap_hi"] - X["ap_lo"]

    # Mean arterial pressure (approximation)
    X["map"] = (
        X["ap_hi"] + (2 * X["ap_lo"])
    ) / 3

    return X, y, audit_df


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    raw_df = pd.read_csv(DATA_PATH, sep=";")

    X, y, audit_df = create_features(raw_df)

    print("=" * 60)
    print("HEARTGUARD AI - FEATURE ENGINEERING")
    print("=" * 60)

    print("\nOriginal dataset shape:", raw_df.shape)
    print("Model feature shape:", X.shape)
    print("Target shape:", y.shape)

    print("\nModel features:")
    for index, column in enumerate(X.columns, start=1):
        print(f"{index}. {column}")

    print("\nMissing values:")
    print(X.isnull().sum())

    print("\nDerived feature statistics:")
    print(
        X[["bmi", "pulse_pressure", "map"]].describe().T
    )

    print("\nTarget distribution:")
    print(y.value_counts())

    print("\nAudit information:")
    print(
        audit_df[
            [
                "height_invalid",
                "weight_invalid",
                "sbp_invalid",
                "dbp_invalid",
                "bp_relationship_invalid",
            ]
        ].sum()
    )

    print("\nFeature engineering completed.")
    print("Original raw dataset remains unchanged.")
    print("=" * 60)


if __name__ == "__main__":
    main()
