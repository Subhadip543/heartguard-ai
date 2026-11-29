
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"


def clean_measurements(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean suspicious measurements without deleting records.

    The original dataframe is not modified.
    """

    data = df.copy()

    # Convert age from days to years.
    data["age"] = data["age"] / 365.25

    # Flag and invalidate suspicious height and weight.
    data["height_invalid"] = (
        (data["height"] < 120)
        | (data["height"] > 220)
    )

    data["weight_invalid"] = (
        (data["weight"] < 30)
        | (data["weight"] > 250)
    )

    data.loc[data["height_invalid"], "height"] = np.nan
    data.loc[data["weight_invalid"], "weight"] = np.nan

    # Flag suspicious systolic and diastolic BP.
    data["sbp_invalid"] = (
        (data["ap_hi"] < 70)
        | (data["ap_hi"] > 250)
    )

    data["dbp_invalid"] = (
        (data["ap_lo"] < 40)
        | (data["ap_lo"] > 150)
    )

    # A BP relationship where SBP <= DBP is suspicious.
    data["bp_relationship_invalid"] = (
        data["ap_hi"] <= data["ap_lo"]
    )

    # Mark only the affected measurements as missing.
    data.loc[data["sbp_invalid"], "ap_hi"] = np.nan
    data.loc[data["dbp_invalid"], "ap_lo"] = np.nan

    # If the BP relationship is invalid, neither reading
    # can be trusted as a valid paired measurement.
    relationship_mask = data["bp_relationship_invalid"]

    data.loc[relationship_mask, ["ap_hi", "ap_lo"]] = np.nan

    return data


def prepare_dataset(df: pd.DataFrame):
    """
    Prepare model inputs and target.

    Returns:
        X: Feature dataframe
        y: Target series
        cleaned_df: Cleaned dataframe for inspection
    """

    data = clean_measurements(df)

    # ID is an identifier, not a predictive feature.
    data = data.drop(columns=["id"])

    # Separate target from model inputs.
    y = data["cardio"].copy()
    X = data.drop(columns=["cardio"])

    return X, y, data


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    raw_df = pd.read_csv(DATA_PATH, sep=";")

    X, y, cleaned_df = prepare_dataset(raw_df)

    print("=" * 60)
    print("HEARTGUARD AI - PREPROCESSING REPORT")
    print("=" * 60)

    print("\nOriginal shape:", raw_df.shape)
    print("Feature shape:", X.shape)
    print("Target shape:", y.shape)

    print("\nTarget distribution:")
    print(y.value_counts())

    print("\nMissing values after cleaning:")
    print(X.isnull().sum())

    print("\nInvalid measurement flags:")

    flag_columns = [
        "height_invalid",
        "weight_invalid",
        "sbp_invalid",
        "dbp_invalid",
        "bp_relationship_invalid",
    ]

    for column in flag_columns:
        print(
            f"{column}: "
            f"{int(cleaned_df[column].sum())}"
        )

    print("\nOriginal dataset remains unchanged.")
    print("=" * 60)


if __name__ == "__main__":
    main()

