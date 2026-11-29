"""
HeartGuard AI - Model Training Pipeline (Batch 1: Baseline Models)

Trains baseline Logistic Regression and Random Forest models using
scikit-learn Pipelines. Includes leakage-free preprocessing, median
imputation, nominal categorical encoding for gender, and scaling for
linear models.
"""

import json
import sys
from pathlib import Path
from typing import Dict, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Ensure src directory is in sys.path for local module resolution
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from feature_engineering import create_features  # noqa: E402

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"

# Feature definitions
# Continuous & discrete numerical/ordinal/binary features handled by numerical pipeline
NUMERICAL_FEATURES = [
    "age",
    "height",
    "weight",
    "ap_hi",
    "ap_lo",
    "bmi",
    "pulse_pressure",
    "map",
    "cholesterol",
    "gluc",
    "smoke",
    "alco",
    "active",
]

# Gender is nominal categorical (values 1 and 2 represent women/men, not ordered)
NOMINAL_CATEGORICAL_FEATURES = ["gender"]

ALL_MODEL_FEATURES = NUMERICAL_FEATURES + NOMINAL_CATEGORICAL_FEATURES


def get_data_splits(
    data_path: Path = DATA_PATH,
    random_state: int = 42,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    save_indices: bool = True,
    load_saved: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.Series]:
    """
    Load raw data, engineer features, and perform or load a stratified train/val/test split.

    Split ratios:
        - Train: 70% (49,000 samples)
        - Validation: 15% (10,500 samples)
        - Test: 15% (10,500 samples)

    The test set is kept strictly untouched for final evaluation only.
    """
    if not data_path.exists():
        raise FileNotFoundError(f"Cardio dataset not found at: {data_path}")

    print(f"Loading raw dataset from: {data_path}")
    raw_df = pd.read_csv(data_path, sep=";")

    print(f"Engineering features using create_features()...")
    X, y, _ = create_features(raw_df)

    if X.shape[0] != 70000 or X.shape[1] != 14:
        raise ValueError(f"Unexpected feature matrix shape: {X.shape}, expected (70000, 14)")

    # If split indices already exist and load_saved is enabled, load them for exact consistency
    indices_path = PROCESSED_DATA_DIR / "split_indices.joblib"
    if load_saved and indices_path.exists():
        print(f"Loading saved split indices from: {indices_path}")
        saved = joblib.load(indices_path)
        X_train, y_train = X.loc[saved["train_indices"]], y.loc[saved["train_indices"]]
        X_val, y_val = X.loc[saved["val_indices"]], y.loc[saved["val_indices"]]
        X_test, y_test = X.loc[saved["test_indices"]], y.loc[saved["test_indices"]]

        print(f"Consistent stratified split loaded:")
        print(f"  Training set:   {X_train.shape[0]:,} samples ({X_train.shape[0]/len(X):.1%}) - Pos: {y_train.sum():,}")
        print(f"  Validation set: {X_val.shape[0]:,} samples ({X_val.shape[0]/len(X):.1%}) - Pos: {y_val.sum():,}")
        print(f"  Test set:       {X_test.shape[0]:,} samples ({X_test.shape[0]/len(X):.1%}) - Pos: {y_test.sum():,} (HELD OUT / UNTOUCHED)")
        return X_train, X_val, X_test, y_train, y_val, y_test

    # Stratified split: first split out train (70%) and temp (30%)
    temp_ratio = val_ratio + test_ratio
    X_train, X_temp, y_train, y_temp = train_test_split(
        X,
        y,
        test_size=temp_ratio,
        random_state=random_state,
        stratify=y,
    )

    # Second split: split temp into validation (50% of temp = 15% overall) and test (15% overall)
    val_sub_ratio = val_ratio / temp_ratio
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp,
        y_temp,
        test_size=(1.0 - val_sub_ratio),
        random_state=random_state,
        stratify=y_temp,
    )

    print(f"Stratified data split completed (seed={random_state}):")
    print(f"  Training set:   {X_train.shape[0]:,} samples ({X_train.shape[0]/len(X):.1%}) - Pos: {y_train.sum():,}")
    print(f"  Validation set: {X_val.shape[0]:,} samples ({X_val.shape[0]/len(X):.1%}) - Pos: {y_val.sum():,}")
    print(f"  Test set:       {X_test.shape[0]:,} samples ({X_test.shape[0]/len(X):.1%}) - Pos: {y_test.sum():,} (HELD OUT / UNTOUCHED)")

    if save_indices:
        PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
        split_indices = {
            "train_indices": list(X_train.index),
            "val_indices": list(X_val.index),
            "test_indices": list(X_test.index),
            "random_state": random_state,
            "train_size": len(X_train),
            "val_size": len(X_val),
            "test_size": len(X_test),
        }
        indices_path = PROCESSED_DATA_DIR / "split_indices.joblib"
        joblib.dump(split_indices, indices_path)
        print(f"Split indices saved to: {indices_path}")

        metadata_path = PROCESSED_DATA_DIR / "split_metadata.json"
        metadata = {
            "total_records": len(X),
            "random_state": random_state,
            "train_samples": len(X_train),
            "train_class_0": int((y_train == 0).sum()),
            "train_class_1": int((y_train == 1).sum()),
            "val_samples": len(X_val),
            "val_class_0": int((y_val == 0).sum()),
            "val_class_1": int((y_val == 1).sum()),
            "test_samples": len(X_test),
            "test_class_0": int((y_test == 0).sum()),
            "test_class_1": int((y_test == 1).sum()),
            "features": list(X.columns),
        }
        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)

    return X_train, X_val, X_test, y_train, y_val, y_test


def get_train_val_splits(
    data_path: Path = DATA_PATH,
    load_saved: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """
    Load strictly training and validation records without loading, constructing,
    or processing the held-out test partition.

    Preserves the exact 70/15/15 split mappings by using saved train and val indices.
    Row-selective CSV parsing ensures test records are never loaded into a DataFrame,
    feature matrix, target vector, or intermediate processing object.

    Returns:
        X_train, X_val, y_train, y_val
    """
    if not data_path.exists():
        raise FileNotFoundError(f"Cardio dataset not found at: {data_path}")

    indices_path = PROCESSED_DATA_DIR / "split_indices.joblib"
    if not (load_saved and indices_path.exists()):
        raise RuntimeError(
            f"Saved split indices not found at {indices_path}. "
            "Please run train.py to initialize split indices."
        )

    # 1. Read saved split indices BEFORE reading dataset
    saved = joblib.load(indices_path)
    train_idx = saved["train_indices"]
    val_idx = saved["val_indices"]

    # Allowed index set: union of train and val indices (59,500 samples)
    needed_indices = set(train_idx) | set(val_idx)

    # 2. Row-selective CSV reading: skip test records during CSV stream ingestion
    # Line 0 is header; for line x >= 1, 0-based data row index is (x - 1).
    # Discard line if (x - 1) is not in needed_indices (quarantines test rows from memory).
    df_train_val = pd.read_csv(
        data_path,
        sep=";",
        skiprows=lambda x: x != 0 and (x - 1) not in needed_indices,
    )

    # 3. Preserve original 0-based dataset row indices
    df_train_val.index = sorted(needed_indices)

    # 4. Run feature engineering strictly on the reduced 59,500-sample DataFrame
    # Test records never enter prepare_dataset() or create_features()
    X_reduced, y_reduced, _ = create_features(df_train_val)

    # 5. Reconstruct X_train, X_val, y_train, y_val using the exact saved index lists
    X_train = X_reduced.loc[train_idx].copy()
    y_train = y_reduced.loc[train_idx].copy()
    X_val = X_reduced.loc[val_idx].copy()
    y_val = y_reduced.loc[val_idx].copy()

    # Explicitly do NOT construct, slice, or inspect test indices or test arrays
    print("Loaded training and validation splits (strict row-selective isolation):")
    print(f"  Training set:   {X_train.shape[0]:,} samples - Pos: {y_train.sum():,}")
    print(f"  Validation set: {X_val.shape[0]:,} samples - Pos: {y_val.sum():,}")
    print("  Test partition: QUARANTINED (Never read into DataFrame, never processed)")

    return X_train, X_val, y_train, y_val


def build_logistic_regression_pipeline(
    random_state: int = 42,
    max_iter: int = 1000,
    solver: str = "lbfgs",
) -> Pipeline:
    """
    Build scikit-learn Pipeline for Logistic Regression.

    Preprocessing:
        - Numerical features: median imputation + StandardScaler
        - Gender (nominal): most_frequent imputation + OneHotEncoder(drop='if_binary')
    Model:
        - LogisticRegression with L2 regularization and lbfgs solver.
    """
    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                ]),
                NUMERICAL_FEATURES,
            ),
            (
                "cat",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("encoder", OneHotEncoder(drop="if_binary", handle_unknown="ignore")),
                ]),
                NOMINAL_CATEGORICAL_FEATURES,
            ),
        ],
        remainder="drop",
    )

    pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", LogisticRegression(solver=solver, max_iter=max_iter, random_state=random_state)),
    ])
    return pipeline


def build_random_forest_pipeline(
    random_state: int = 42,
    n_estimators: int = 100,
) -> Pipeline:
    """
    Build scikit-learn Pipeline for Random Forest Classifier.

    Preprocessing:
        - Numerical features: median imputation (scaling not required)
        - Gender (nominal): most_frequent imputation + OneHotEncoder(drop='if_binary')
    Model:
        - RandomForestClassifier with fixed random seed.
    """
    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                SimpleImputer(strategy="median"),
                NUMERICAL_FEATURES,
            ),
            (
                "cat",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("encoder", OneHotEncoder(drop="if_binary", handle_unknown="ignore")),
                ]),
                NOMINAL_CATEGORICAL_FEATURES,
            ),
        ],
        remainder="drop",
    )

    pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", RandomForestClassifier(n_estimators=n_estimators, random_state=random_state, n_jobs=-1)),
    ])
    return pipeline


def train_models(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    random_state: int = 42,
) -> Dict[str, Pipeline]:
    """
    Train both baseline models on training data only.

    Avoids data leakage by fitting transformers strictly on X_train.
    """
    print("\n" + "=" * 60)
    print("TRAINING BASELINE MODELS")
    print("=" * 60)

    # 1. Logistic Regression
    print("\n1. Training Logistic Regression baseline...")
    lr_pipeline = build_logistic_regression_pipeline(random_state=random_state)
    lr_pipeline.fit(X_train, y_train)
    lr_clf: LogisticRegression = lr_pipeline.named_steps["classifier"]
    print(f"   Convergence achieved in {lr_clf.n_iter_[0]} iterations (solver='lbfgs')")

    # 2. Random Forest Classifier
    print("\n2. Training Random Forest baseline...")
    rf_pipeline = build_random_forest_pipeline(random_state=random_state)
    rf_pipeline.fit(X_train, y_train)
    print("   Random Forest trained with 100 trees.")

    return {
        "logistic_regression": lr_pipeline,
        "random_forest": rf_pipeline,
    }


def save_models(
    models: Dict[str, Pipeline],
    models_dir: Path = MODELS_DIR,
) -> Dict[str, Path]:
    """Save trained pipeline artifacts using joblib."""
    models_dir.mkdir(parents=True, exist_ok=True)
    saved_paths = {}

    for name, pipeline in models.items():
        artifact_path = models_dir / f"{name}_baseline.joblib"
        joblib.dump(pipeline, artifact_path)
        saved_paths[name] = artifact_path
        file_size_mb = artifact_path.stat().st_size / (1024 * 1024)
        print(f"Saved {name} pipeline -> {artifact_path} ({file_size_mb:.2f} MB)")

    return saved_paths


def main():
    print("=" * 60)
    print("HEARTGUARD AI - MODEL TRAINING PIPELINE (BATCH 1)")
    print("=" * 60)

    # Step 1: Data preparation and splitting
    X_train, X_val, X_test, y_train, y_val, y_test = get_data_splits()

    # Step 2 & 3: Build pipelines and train baseline models
    trained_models = train_models(X_train, y_train)

    # Step 5: Save model artifacts
    save_models(trained_models)

    print("\n" + "=" * 60)
    print("TRAINING PIPELINE COMPLETE")
    print("Note: Test set was reserved and left completely untouched.")
    print("=" * 60)


if __name__ == "__main__":
    main()
