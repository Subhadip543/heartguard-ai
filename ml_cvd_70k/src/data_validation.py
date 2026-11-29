
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"

REQUIRED_COLUMNS = [
    "id",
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
    "cardio",
]

ALLOWED_VALUES = {
    "gender": {1, 2},
    "cholesterol": {1, 2, 3},
    "gluc": {1, 2, 3},
    "smoke": {0, 1},
    "alco": {0, 1},
    "active": {0, 1},
    "cardio": {0, 1},
}


def validate_dataset(df: pd.DataFrame) -> bool:
    """Validate the raw dataset structure and basic values."""

    errors = []

    print("=" * 60)
    print("HEARTGUARD AI - DATA VALIDATION")
    print("=" * 60)

    # 1. Required columns
    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    unexpected_columns = [
        column for column in df.columns
        if column not in REQUIRED_COLUMNS
    ]

    if missing_columns:
        errors.append(f"Missing columns: {missing_columns}")

    if unexpected_columns:
        errors.append(f"Unexpected columns: {unexpected_columns}")

    # Stop if the schema is incorrect.
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return False

    print("\n1. Schema: PASS")

    # 2. Empty values
    missing_count = int(df.isnull().sum().sum())

    print(f"\n2. Missing values: {missing_count}")

    if missing_count:
        errors.append("Raw dataset contains missing values.")

    # 3. Duplicate IDs
    duplicate_ids = int(df["id"].duplicated().sum())

    print(f"\n3. Duplicate IDs: {duplicate_ids}")

    if duplicate_ids:
        errors.append("Duplicate record IDs found.")

    # 4. Categorical values
    print("\n4. Categorical value validation")

    for column, allowed in ALLOWED_VALUES.items():
        actual = set(df[column].dropna().unique())
        invalid = actual - allowed

        print(f"{column}: {sorted(actual)}")

        if invalid:
            errors.append(
                f"Unexpected values in {column}: {invalid}"
            )

    # 5. Basic age validation
    invalid_age = int(
        (~df["age"].between(0, 365 * 120)).sum()
    )

    print(f"\n5. Invalid age values: {invalid_age}")

    if invalid_age:
        errors.append("Age contains invalid values.")

    # 6. Target validation
    target_values = set(df["cardio"].unique())

    print(f"\n6. Target values: {sorted(target_values)}")

    # 7. Final result
    print("\n" + "=" * 60)

    if errors:
        print("VALIDATION FAILED")

        for error in errors:
            print(f"- {error}")

        return False

    print("VALIDATION PASSED")
    print("=" * 60)

    return True


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH, sep=";")

    is_valid = validate_dataset(df)

    if not is_valid:
        raise ValueError("Dataset validation failed.")

    print(f"\nDataset shape: {df.shape}")


if __name__ == "__main__":
    main()
