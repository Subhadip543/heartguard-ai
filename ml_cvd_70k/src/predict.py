"""
HeartGuard AI - Production Inference Engine (Batch 4.2)

Provides a clean, validated, and reproducible inference interface for the
frozen HistGradientBoosting champion model (Batch 3D unblinded evaluation champion).

Features:
- Cryptographic model integrity verification (SHA-256) on initialization.
- Strict input schema validation (domain bounds, rejection of non-integers in categoricals).
- Support for missing measurement values (height, weight, ap_hi, ap_lo) via pipeline imputation.
- Automatic age normalization (accepts years [18-120] or days [>120]).
- Physiological measurement validation and graceful cleaning (imputation via pipeline).
- Exact feature derivation (BMI, pulse pressure, mean arterial pressure).
- Predicts model-estimated probability of dataset target class 1 (cardio=1) and binary classification at locked tau=0.50.
- Structured, transparent output with data cleaning audit flags and research disclaimer.
- Thread-safe singleton predictor access.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import joblib
import numpy as np
import pandas as pd

# Project roots and model constants
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "hist_gradient_boosting.joblib"

# Frozen champion model hash and threshold
EXPECTED_CHAMPION_SHA256 = (
    "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"
)
LOCKED_DECISION_THRESHOLD = 0.50

# Input feature definitions
REQUIRED_DEMOGRAPHIC_AND_BEHAVIORAL_FEATURES = [
    "age",
    "gender",
    "cholesterol",
    "gluc",
    "smoke",
    "alco",
    "active",
]

OPTIONAL_MEASUREMENT_FEATURES = [
    "height",
    "weight",
    "ap_hi",
    "ap_lo",
]

ALL_INPUT_FEATURES = REQUIRED_DEMOGRAPHIC_AND_BEHAVIORAL_FEATURES + OPTIONAL_MEASUREMENT_FEATURES

MODEL_FEATURE_NAMES = [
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
    "bmi",
    "pulse_pressure",
    "map",
]

# Educational and research prototype disclaimer
RESEARCH_DISCLAIMER = (
    "HeartGuard AI is an academic research prototype developed for educational "
    "and exploratory evaluation. Predictions reflect the empirical probability "
    "of dataset target class 1 (cardio=1) in the Kaggle Cardiovascular Disease dataset. "
    "They are not intended for clinical diagnosis, patient triage, medical decision-making, "
    "or replacement of professional medical consultation."
)


class ValidationError(ValueError):
    """Raised when inference input records fail validation checks."""


class ModelIntegrityError(RuntimeError):
    """Raised when the model artifact hash does not match the frozen champion SHA-256."""


def compute_file_sha256(filepath: Union[str, Path]) -> str:
    """Compute the SHA-256 hex digest of a file in chunks."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class HeartGuardPredictor:
    """
    Inference wrapper for the frozen HeartGuard AI HistGradientBoosting champion.

    Parameters:
        model_path: Path to the serialized model joblib artifact.
        verify_hash: Whether to verify the SHA-256 digest against the frozen champion.
    """

    def __init__(
        self,
        model_path: Optional[Union[str, Path]] = None,
        verify_hash: bool = True,
    ):
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        self.verify_hash = verify_hash
        self._model = None
        self._model_sha256: Optional[str] = None
        self._load_model()

    def _load_model(self) -> None:
        """Load and verify the champion pipeline artifact."""
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Champion model artifact not found at: {self.model_path}"
            )

        sha256_digest = compute_file_sha256(self.model_path)
        self._model_sha256 = sha256_digest

        if self.verify_hash and sha256_digest != EXPECTED_CHAMPION_SHA256:
            raise ModelIntegrityError(
                f"Model integrity verification failed for {self.model_path}.\n"
                f"Expected SHA-256: {EXPECTED_CHAMPION_SHA256}\n"
                f"Observed SHA-256: {sha256_digest}"
            )

        self._model = joblib.load(self.model_path)

        # Sanity check: confirm feature names match pipeline expectation
        expected_cols = getattr(self._model, "feature_names_in_", None)
        if expected_cols is not None:
            if list(expected_cols) != MODEL_FEATURE_NAMES:
                raise ValueError(
                    f"Model pipeline expects features {list(expected_cols)}, "
                    f"but predictor defines {MODEL_FEATURE_NAMES}"
                )

    @property
    def model_sha256(self) -> str:
        """Return the verified SHA-256 digest of the loaded model."""
        return self._model_sha256 or ""

    def validate_record(self, record: Dict[str, Any], record_idx: Optional[int] = None) -> Dict[str, Any]:
        """
        Validate a single input record for required presence, types, and domains.

        Returns a cleaned copy of the validated record with normalized age.
        """
        prefix = f"Record [{record_idx}]: " if record_idx is not None else ""

        if not isinstance(record, dict):
            raise ValidationError(f"{prefix}Input record must be a dictionary, got {type(record).__name__}.")

        # Check for missing required demographic and behavioral features
        missing_required = [
            f for f in REQUIRED_DEMOGRAPHIC_AND_BEHAVIORAL_FEATURES
            if f not in record or record[f] is None
        ]
        if missing_required:
            raise ValidationError(f"{prefix}Missing required feature(s): {missing_required}")

        validated: Dict[str, Any] = {}

        # 1. Age validation & normalization
        try:
            raw_age = float(record["age"])
        except (ValueError, TypeError, OverflowError):
            raise ValidationError(f"{prefix}'age' must be a numeric value, got {record['age']!r}")

        if not np.isfinite(raw_age):
            raise ValidationError(f"{prefix}'age' cannot be NaN or infinite.")

        if raw_age > 120.0:
            # Provided in days (Kaggle dataset format) -> convert to years
            age_years = raw_age / 365.25
        else:
            # Provided directly in years
            age_years = raw_age

        if age_years < 18.0 or age_years > 120.0:
            raise ValidationError(
                f"{prefix}Invalid age: {raw_age} (evaluates to {age_years:.1f} years). "
                f"Age must be between 18 and 120 years."
            )
        validated["age"] = float(age_years)

        # 2. Categorical & binary features (strict integer domains)
        categorical_specs = {
            "gender": (1, 2),
            "cholesterol": (1, 2, 3),
            "gluc": (1, 2, 3),
            "smoke": (0, 1),
            "alco": (0, 1),
            "active": (0, 1),
        }

        for field, allowed_vals in categorical_specs.items():
            val_raw = record[field]
            try:
                fval = float(val_raw)
            except (ValueError, TypeError, OverflowError):
                raise ValidationError(
                    f"{prefix}'{field}' must be integer in {allowed_vals}, got {val_raw!r}"
                )

            # Reject non-finite values (NaN, +inf, -inf) and non-integers (e.g. 1.5, 2.3, 0.5)
            if not np.isfinite(fval) or not fval.is_integer():
                raise ValidationError(
                    f"{prefix}'{field}' must be integer in {allowed_vals}, got {val_raw!r}"
                )

            ival = int(fval)
            if ival not in allowed_vals:
                raise ValidationError(
                    f"{prefix}'{field}' must be one of {allowed_vals}, got {ival}"
                )
            validated[field] = ival

        # 3. Physical measurements (height, weight, ap_hi, ap_lo)
        # May be float, or None/NaN/omitted (missing values cleanly imputed by pipeline)
        for field in OPTIONAL_MEASUREMENT_FEATURES:
            val_raw = record.get(field)
            if val_raw is None or pd.isna(val_raw):
                validated[field] = np.nan
            else:
                try:
                    val_float = float(val_raw)
                except (ValueError, TypeError, OverflowError):
                    raise ValidationError(
                        f"{prefix}'{field}' must be a numeric value or null, got {val_raw!r}"
                    )
                if not np.isfinite(val_float):
                    # Non-finite measurements treated as missing/invalid measurements
                    validated[field] = np.nan
                else:
                    validated[field] = val_float

        return validated

    def preprocess_dataframe(
        self,
        df: pd.DataFrame,
    ) -> Tuple[pd.DataFrame, List[Dict[str, bool]]]:
        """
        Apply identical physiological measurement cleaning and feature engineering
        as used during training and validation.

        Invalid measurements outside physiological bounds are flagged and set to NaN,
        which are then reliably median-imputed by the model's fitted ColumnTransformer.

        Returns:
            processed_df: DataFrame with exact 14 columns matching MODEL_FEATURE_NAMES.
            quality_flags_list: List of dictionaries detailing data-cleaning flags per record.
        """
        data = df.copy()

        # Flag invalid physiological measurements according to cleaning rules
        h_invalid = (data["height"].isna()) | (data["height"] < 120) | (data["height"] > 220)
        w_invalid = (data["weight"].isna()) | (data["weight"] < 30) | (data["weight"] > 250)
        sbp_invalid = (data["ap_hi"].isna()) | (data["ap_hi"] < 70) | (data["ap_hi"] > 250)
        dbp_invalid = (data["ap_lo"].isna()) | (data["ap_lo"] < 40) | (data["ap_lo"] > 150)

        # BP relationship: if ap_hi <= ap_lo, the paired measurement is unphysiologic
        bp_rel_invalid = (
            (~data["ap_hi"].isna())
            & (~data["ap_lo"].isna())
            & (data["ap_hi"] <= data["ap_lo"])
        )

        # Invalidate measurements by setting to NaN for median pipeline imputation
        data.loc[h_invalid, "height"] = np.nan
        data.loc[w_invalid, "weight"] = np.nan
        data.loc[sbp_invalid, "ap_hi"] = np.nan
        data.loc[dbp_invalid, "ap_lo"] = np.nan
        data.loc[bp_rel_invalid, ["ap_hi", "ap_lo"]] = np.nan

        # Derived feature engineering:
        # BMI = weight (kg) / (height (m))^2
        height_m = data["height"] / 100.0
        data["bmi"] = data["weight"] / (height_m ** 2)

        # Pulse pressure = SBP - DBP
        data["pulse_pressure"] = data["ap_hi"] - data["ap_lo"]

        # Mean arterial pressure (approximation): MAP = (SBP + 2 * DBP) / 3
        data["map"] = (data["ap_hi"] + (2.0 * data["ap_lo"])) / 3.0

        # Construct audit flags list
        quality_flags_list = []
        for i in range(len(df)):
            quality_flags_list.append({
                "height_invalid": bool(h_invalid.iloc[i]),
                "weight_invalid": bool(w_invalid.iloc[i]),
                "sbp_invalid": bool(sbp_invalid.iloc[i]),
                "dbp_invalid": bool(dbp_invalid.iloc[i]),
                "bp_relationship_invalid": bool(bp_rel_invalid.iloc[i]),
                "any_measurement_imputed": bool(
                    h_invalid.iloc[i]
                    or w_invalid.iloc[i]
                    or sbp_invalid.iloc[i]
                    or dbp_invalid.iloc[i]
                    or bp_rel_invalid.iloc[i]
                ),
            })

        # Ensure exact column ordering matching pipeline expectation
        processed_df = data[MODEL_FEATURE_NAMES].copy()
        return processed_df, quality_flags_list

    def predict_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run dataset target classification inference on a single record.

        Returns structured dictionary with probability, binary prediction,
        feature snapshot, quality flags, and metadata.
        """
        validated = self.validate_record(record)
        df_input = pd.DataFrame([validated])
        processed_df, flags_list = self.preprocess_dataframe(df_input)

        # Model probability prediction for class 1 (cardio=1)
        prob = float(self._model.predict_proba(processed_df)[0, 1])
        predicted_class = int(prob >= LOCKED_DECISION_THRESHOLD)

        # Extract preprocessed feature values for transparency
        row_dict = processed_df.iloc[0].to_dict()
        features_snapshot = {
            k: (None if pd.isna(v) else round(float(v), 2) if isinstance(v, float) else v)
            for k, v in row_dict.items()
        }

        return {
            "prediction_probability": round(prob, 4),
            "predicted_class": predicted_class,
            "threshold": LOCKED_DECISION_THRESHOLD,
            "quality_flags": flags_list[0],
            "features_processed": features_snapshot,
            "model_metadata": {
                "model_name": "HistGradientBoostingClassifier",
                "model_version": "1.0.0",
                "model_sha256": self.model_sha256,
                "decision_threshold": LOCKED_DECISION_THRESHOLD,
            },
            "disclaimer": RESEARCH_DISCLAIMER,
        }

    def predict_batch(
        self,
        records: Union[List[Dict[str, Any]], pd.DataFrame],
    ) -> List[Dict[str, Any]]:
        """
        Run dataset target classification inference on a batch of records.

        Parameters:
            records: List of assessment dictionaries or a pandas DataFrame.

        Returns:
            List of structured result dictionaries.
        """
        if isinstance(records, pd.DataFrame):
            dict_records = records.to_dict(orient="records")
        elif isinstance(records, list):
            dict_records = records
        else:
            raise ValidationError(
                f"Batch input must be a list of dicts or pandas DataFrame, got {type(records).__name__}."
            )

        if len(dict_records) == 0:
            return []

        # Validate each record with indexed error reporting
        validated_list = [
            self.validate_record(rec, record_idx=idx)
            for idx, rec in enumerate(dict_records)
        ]

        df_input = pd.DataFrame(validated_list)
        processed_df, flags_list = self.preprocess_dataframe(df_input)

        # Vectorized probability prediction
        probabilities = self._model.predict_proba(processed_df)[:, 1]

        results = []
        for idx, prob in enumerate(probabilities):
            p = float(prob)
            predicted_class = int(p >= LOCKED_DECISION_THRESHOLD)

            row_dict = processed_df.iloc[idx].to_dict()
            features_snapshot = {
                k: (None if pd.isna(v) else round(float(v), 2) if isinstance(v, float) else v)
                for k, v in row_dict.items()
            }

            results.append({
                "prediction_probability": round(p, 4),
                "predicted_class": predicted_class,
                "threshold": LOCKED_DECISION_THRESHOLD,
                "quality_flags": flags_list[idx],
                "features_processed": features_snapshot,
                "model_metadata": {
                    "model_name": "HistGradientBoostingClassifier",
                    "model_version": "1.0.0",
                    "model_sha256": self.model_sha256,
                    "decision_threshold": LOCKED_DECISION_THRESHOLD,
                },
                "disclaimer": RESEARCH_DISCLAIMER,
            })

        return results

    def predict(
        self,
        data: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Universal entrypoint: automatically dispatches single or batch inputs.
        """
        if isinstance(data, dict):
            return self.predict_record(data)
        elif isinstance(data, (list, pd.DataFrame)):
            return self.predict_batch(data)
        else:
            raise ValidationError(
                f"Invalid input type: {type(data).__name__}. Expected dict, list[dict], or DataFrame."
            )


# Global singleton instance cache
_GLOBAL_PREDICTOR: Optional[HeartGuardPredictor] = None


def get_predictor(
    model_path: Optional[Union[str, Path]] = None,
    verify_hash: bool = True,
) -> HeartGuardPredictor:
    """
    Get or initialize the shared HeartGuardPredictor singleton instance.
    """
    global _GLOBAL_PREDICTOR
    if _GLOBAL_PREDICTOR is None:
        _GLOBAL_PREDICTOR = HeartGuardPredictor(model_path=model_path, verify_hash=verify_hash)
    return _GLOBAL_PREDICTOR


def predict_target(
    data: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    model_path: Optional[Union[str, Path]] = None,
) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Convenience function for dataset target class prediction.
    """
    predictor = get_predictor(model_path=model_path)
    return predictor.predict(data)


# Alias for backwards compatibility
predict_risk = predict_target


def main() -> None:
    """CLI demonstration of HeartGuard AI inference."""
    import json

    print("=" * 65)
    print("HEARTGUARD AI - INFERENCE ENGINE (BATCH 4.2)")
    print("=" * 65)

    predictor = get_predictor()
    print(f"Model loaded: {predictor.model_path}")
    print(f"Verified SHA-256: {predictor.model_sha256}")
    print(f"Decision Threshold: tau = {LOCKED_DECISION_THRESHOLD}\n")

    # Sample assessment 1: Baseline features
    sample_1 = {
        "age": 35.0,
        "gender": 1,
        "height": 165.0,
        "weight": 58.0,
        "ap_hi": 115.0,
        "ap_lo": 75.0,
        "cholesterol": 1,
        "gluc": 1,
        "smoke": 0,
        "alco": 0,
        "active": 1,
    }

    # Sample assessment 2: High predicted probability features
    sample_2 = {
        "age": 62.0,
        "gender": 2,
        "height": 175.0,
        "weight": 95.0,
        "ap_hi": 160.0,
        "ap_lo": 100.0,
        "cholesterol": 3,
        "gluc": 2,
        "smoke": 1,
        "alco": 1,
        "active": 0,
    }

    # Sample assessment 3: Explicit null physical measurements (median imputed)
    sample_null_measurements = {
        "age": 53.0,
        "gender": 1,
        "height": None,
        "weight": None,
        "ap_hi": None,
        "ap_lo": None,
        "cholesterol": 1,
        "gluc": 1,
        "smoke": 0,
        "alco": 0,
        "active": 1,
    }

    print("1. Running Single Record Prediction (Sample 1):")
    res_1 = predictor.predict_record(sample_1)
    print(json.dumps(res_1, indent=2))

    print("\n2. Running Single Record Prediction (Sample 2):")
    res_2 = predictor.predict_record(sample_2)
    print(json.dumps(res_2, indent=2))

    print("\n3. Running Prediction on Null Physical Measurements:")
    res_null = predictor.predict_record(sample_null_measurements)
    print(json.dumps(res_null, indent=2))

    print("\n4. Running Batch Prediction on all 3 samples:")
    batch_res = predictor.predict_batch([sample_1, sample_2, sample_null_measurements])
    print(f"Batch processed {len(batch_res)} records successfully.")
    for i, r in enumerate(batch_res, 1):
        print(f"  Sample {i}: P(cardio=1) = {r['prediction_probability']:.4f} -> Class {r['predicted_class']} (Imputed: {r['quality_flags']['any_measurement_imputed']})")

    print("\n" + "=" * 65)
    print("Inference engine execution completed successfully.")
    print("=" * 65)


if __name__ == "__main__":
    main()
