
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"


def analyze_bp_patterns():
    df = pd.read_csv(DATA_PATH, sep=";")

    # Independent BP flags
    df["invalid_sbp"] = df["ap_hi"] <= 0
    df["extreme_sbp"] = (df["ap_hi"] < 70) | (df["ap_hi"] > 250)

    df["invalid_dbp"] = df["ap_lo"] <= 0
    df["extreme_dbp"] = (df["ap_lo"] < 40) | (df["ap_lo"] > 150)

    df["sbp_le_dbp"] = df["ap_hi"] <= df["ap_lo"]

    flag_columns = [
        "invalid_sbp",
        "extreme_sbp",
        "invalid_dbp",
        "extreme_dbp",
        "sbp_le_dbp",
    ]

    df["number_of_flags"] = df[flag_columns].sum(axis=1)

    print("=" * 65)
    print("BLOOD PRESSURE PATTERN ANALYSIS")
    print("=" * 65)

    print("\n1. NUMBER OF FLAGS PER RECORD")
    print(df["number_of_flags"].value_counts().sort_index())

    print("\n2. FLAG COMBINATIONS")
    combinations = (
        df.loc[df["number_of_flags"] > 0, flag_columns]
        .value_counts()
        .reset_index(name="records")
    )
    print(combinations.to_string(index=False))

    print("\n3. SBP <= DBP: VALUE DISTRIBUTION")
    print(
        df.loc[
            df["sbp_le_dbp"],
            ["ap_hi", "ap_lo", "cardio"],
        ]
        .groupby(["ap_hi", "ap_lo", "cardio"])
        .size()
        .sort_values(ascending=False)
        .head(20)
    )

    print("\n4. BP FLAG COUNTS BY TARGET")
    for column in flag_columns:
        print(f"\n{column}")
        print(pd.crosstab(df[column], df["cardio"]))

    print("\n5. MOST EXTREME BP RECORDS")
    suspicious = df[df["number_of_flags"] > 0].copy()

    print(
        suspicious.assign(
            bp_difference=suspicious["ap_hi"] - suspicious["ap_lo"]
        )
        .sort_values("ap_hi", key=lambda s: s.abs(), ascending=False)
        [
            ["id", "ap_hi", "ap_lo", "cardio", "number_of_flags"]
        ]
        .head(30)
        .to_string(index=False)
    )

    print("\nNo records were changed.")
    print("=" * 65)


if __name__ == "__main__":
    analyze_bp_patterns()
