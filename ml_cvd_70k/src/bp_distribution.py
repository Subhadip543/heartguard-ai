
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"


def analyze_bp_distribution():
    df = pd.read_csv(DATA_PATH, sep=";")

    print("=" * 65)
    print("BLOOD PRESSURE DISTRIBUTION ANALYSIS")
    print("=" * 65)

    ranges = {
        "SBP 70-250": df["ap_hi"].between(70, 250),
        "SBP 90-200": df["ap_hi"].between(90, 200),
        "DBP 40-150": df["ap_lo"].between(40, 150),
        "DBP 50-130": df["ap_lo"].between(50, 130),
        "Both BP ranges valid (70-250 / 40-150)": (
            df["ap_hi"].between(70, 250)
            & df["ap_lo"].between(40, 150)
        ),
        "Both ranges valid and SBP > DBP": (
            df["ap_hi"].between(70, 250)
            & df["ap_lo"].between(40, 150)
            & (df["ap_hi"] > df["ap_lo"])
        ),
    }

    print("\n1. RANGE COUNTS")

    for name, mask in ranges.items():
        count = int(mask.sum())
        print(
            f"{name}: {count:,} "
            f"({count / len(df) * 100:.2f}%)"
        )

    print("\n2. MOST COMMON SBP VALUES")
    print(df["ap_hi"].value_counts().head(20))

    print("\n3. MOST COMMON DBP VALUES")
    print(df["ap_lo"].value_counts().head(20))

    print("\n4. BP STATISTICS FOR PLAUSIBLE RANGE")

    valid = df[
        df["ap_hi"].between(70, 250)
        & df["ap_lo"].between(40, 150)
        & (df["ap_hi"] > df["ap_lo"])
    ]

    print(valid[["ap_hi", "ap_lo"]].describe())

    print("\n5. TARGET DISTRIBUTION IN PLAUSIBLE BP RECORDS")
    print(valid["cardio"].value_counts())
    print(valid["cardio"].value_counts(normalize=True) * 100)

    print("\nNo records were modified.")
    print("=" * 65)


if __name__ == "__main__":
    analyze_bp_distribution()

