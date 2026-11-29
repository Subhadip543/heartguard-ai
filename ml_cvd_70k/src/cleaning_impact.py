
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"


def analyze_cleaning_impact():
    df = pd.read_csv(DATA_PATH, sep=";")

    # Individual investigation flags.
    flags = {
        "Invalid SBP (<= 0)": df["ap_hi"] <= 0,
        "SBP outside 70-250": (
            (df["ap_hi"] < 70) | (df["ap_hi"] > 250)
        ),
        "Invalid DBP (<= 0)": df["ap_lo"] <= 0,
        "DBP outside 40-150": (
            (df["ap_lo"] < 40) | (df["ap_lo"] > 150)
        ),
        "SBP <= DBP": df["ap_hi"] <= df["ap_lo"],
        "Height outside 120-220": (
            (df["height"] < 120) | (df["height"] > 220)
        ),
        "Weight outside 30-250": (
            (df["weight"] < 30) | (df["weight"] > 250)
        ),
    }

    print("=" * 65)
    print("CLEANING IMPACT ANALYSIS")
    print("=" * 65)

    # 1. Individual flag counts.
    print("\n1. INDIVIDUAL FLAG COUNTS")

    for name, mask in flags.items():
        print(f"{name}: {int(mask.sum())}")

    # 2. Combined BP flags.
    bp_flags = [
        flags["Invalid SBP (<= 0)"],
        flags["SBP outside 70-250"],
        flags["Invalid DBP (<= 0)"],
        flags["DBP outside 40-150"],
        flags["SBP <= DBP"],
    ]

    bp_flagged = pd.concat(bp_flags, axis=1).any(axis=1)

    # 3. All measurement flags combined.
    all_flagged = pd.concat(
        list(flags.values()), axis=1
    ).any(axis=1)

    print("\n2. UNIQUE FLAGGED RECORDS")

    print(
        f"BP flagged: {int(bp_flagged.sum())} "
        f"({bp_flagged.mean() * 100:.2f}%)"
    )

    print(
        f"Any measurement flagged: {int(all_flagged.sum())} "
        f"({all_flagged.mean() * 100:.2f}%)"
    )

    # 4. Target distribution before and after simulated filtering.
    def show_distribution(name, data):
        print(f"\n{name}")
        print(data["cardio"].value_counts().sort_index())
        print(
            "Positive class percentage:",
            round(data["cardio"].mean() * 100, 2),
            "%"
        )

    print("\n3. TARGET DISTRIBUTION COMPARISON")

    show_distribution("Original dataset", df)

    show_distribution(
        "After excluding BP-flagged records (simulation only)",
        df.loc[~bp_flagged]
    )

    show_distribution(
        "After excluding all flagged records (simulation only)",
        df.loc[~all_flagged]
    )

    # 5. Target distribution among flagged records.
    print("\n4. FLAGGED VS UNFLAGGED TARGET DISTRIBUTION")

    comparison = pd.DataFrame({
        "BP flagged": df.loc[bp_flagged, "cardio"].value_counts(
            normalize=True
        ),
        "BP unflagged": df.loc[~bp_flagged, "cardio"].value_counts(
            normalize=True
        ),
    }).fillna(0) * 100

    print(comparison.round(2))

    # 6. Remaining dataset size.
    print("\n5. RECORD RETENTION")

    print(f"Original records: {len(df)}")
    print(f"After BP filtering: {(~bp_flagged).sum()}")
    print(f"After all filtering: {(~all_flagged).sum()}")

    print("\nNo records were deleted or modified.")
    print("=" * 65)


if __name__ == "__main__":
    analyze_cleaning_impact()
