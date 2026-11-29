
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"


def audit_outliers():
    df = pd.read_csv(DATA_PATH, sep=";")

    # Broad review thresholds, NOT automatic deletion rules.
    checks = {
        "Height below 120 or above 220 cm":
            (df["height"] < 120) | (df["height"] > 220),

        "Weight below 30 or above 250 kg":
            (df["weight"] < 30) | (df["weight"] > 250),

        "Systolic BP non-positive":
            df["ap_hi"] <= 0,

        "Systolic BP outside 70-250":
            (df["ap_hi"] < 70) | (df["ap_hi"] > 250),

        "Diastolic BP non-positive":
            df["ap_lo"] <= 0,

        "Diastolic BP outside 40-150":
            (df["ap_lo"] < 40) | (df["ap_lo"] > 150),

        "Systolic BP <= diastolic BP":
            df["ap_hi"] <= df["ap_lo"],
    }

    print("=" * 65)
    print("HEARTGUARD AI - OUTLIER AUDIT")
    print("=" * 65)

    print("\n1. FLAGGED RECORD COUNTS")

    for description, condition in checks.items():
        count = int(condition.sum())
        percentage = count / len(df) * 100

        print(
            f"{description}: "
            f"{count} records ({percentage:.2f}%)"
        )

    print("\n2. BLOOD PRESSURE EXTREMES")

    for column in ["ap_hi", "ap_lo"]:
        print(f"\n{column} - 20 lowest values:")
        print(df[column].value_counts().sort_index().head(20))

        print(f"\n{column} - 20 highest values:")
        print(df[column].value_counts().sort_index().tail(20))

    print("\n3. INVALID BP RELATIONSHIP BY TARGET")

    invalid_relation = df["ap_hi"] <= df["ap_lo"]

    print(
        pd.crosstab(
            invalid_relation,
            df["cardio"],
            rownames=["SBP <= DBP"],
            colnames=["CVD target"],
        )
    )

    print("\n4. EXTREME BP EXAMPLES")

    suspicious_bp = (
        (df["ap_hi"] < 70)
        | (df["ap_hi"] > 250)
        | (df["ap_lo"] < 40)
        | (df["ap_lo"] > 150)
        | (df["ap_hi"] <= df["ap_lo"])
    )

    print(
        df.loc[
            suspicious_bp,
            ["id", "age", "ap_hi", "ap_lo", "cardio"],
        ].head(25).to_string(index=False)
    )

    print("\n5. HEIGHT AND WEIGHT EXTREMES")

    print(
        df.loc[
            (df["height"] < 120)
            | (df["height"] > 220)
            | (df["weight"] < 30)
            | (df["weight"] > 250),
            ["id", "height", "weight", "cardio"],
        ].head(25).to_string(index=False)
    )

    print("\n" + "=" * 65)
    print("AUDIT COMPLETE - NO RECORDS WERE MODIFIED")
    print("=" * 65)


if __name__ == "__main__":
    audit_outliers()
