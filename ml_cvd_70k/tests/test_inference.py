"""
HeartGuard AI - Synthetic Inference Unit Tests (Batch 4.2)

Comprehensive unit test suite for the production inference engine (src/predict.py)
and the frozen HistGradientBoosting champion model artifact.

Tests verify:
- Model artifact loading and SHA-256 integrity verification.
- Rejection of tampered/corrupted models.
- Single-record prediction and structured response format (prediction_probability, predicted_class).
- Batch prediction across lists of dicts and pandas DataFrames.
- Handling of age in years versus days.
- Rejection of fractional categorical inputs (gender=1.5, cholesterol=2.3, smoke=0.5).
- Rejection of non-finite categoricals (NaN, +inf, -inf) and unhandled OverflowError prevention.
- Explicit null values in physical measurements (height, weight, ap_hi, ap_lo) and correct imputation.
- Rejection of missing required demographic/behavioral fields.
- Decision threshold semantics at tau = 0.50.
- Inference determinism and probability bounds.
- Module-level helpers (singleton get_predictor, predict_target, predict_risk).
"""

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Ensure src directory is in sys.path
TEST_DIR = Path(__file__).resolve().parent
SRC_DIR = TEST_DIR.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from predict import (  # noqa: E402
    EXPECTED_CHAMPION_SHA256,
    LOCKED_DECISION_THRESHOLD,
    MODEL_FEATURE_NAMES,
    OPTIONAL_MEASUREMENT_FEATURES,
    REQUIRED_DEMOGRAPHIC_AND_BEHAVIORAL_FEATURES,
    RESEARCH_DISCLAIMER,
    HeartGuardPredictor,
    ModelIntegrityError,
    ValidationError,
    compute_file_sha256,
    get_predictor,
    predict_risk,
    predict_target,
)


@pytest.fixture(scope="module")
def valid_assessment_1():
    return {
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


@pytest.fixture(scope="module")
def valid_assessment_2():
    return {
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


@pytest.fixture(scope="module")
def predictor():
    return get_predictor()


# ----------------------------------------------------------------------
# 1. Integrity & Loading Tests
# ----------------------------------------------------------------------

def test_champion_sha256_constant():
    """Verify champion SHA-256 constant matches the frozen champion hash."""
    assert EXPECTED_CHAMPION_SHA256 == (
        "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"
    )


def test_predictor_loads_and_verifies_hash(predictor):
    """Confirm default predictor loads existing model and matches verified hash."""
    assert predictor.model_sha256 == EXPECTED_CHAMPION_SHA256
    assert predictor._model is not None


def test_predictor_rejects_tampered_model(tmp_path):
    """Confirm ModelIntegrityError is raised when file hash does not match expected champion."""
    fake_model = tmp_path / "corrupted_model.joblib"
    fake_model.write_bytes(b"corrupted binary data")

    with pytest.raises(ModelIntegrityError, match="Model integrity verification failed"):
        HeartGuardPredictor(model_path=fake_model, verify_hash=True)


def test_predictor_missing_model_file():
    """Confirm FileNotFoundError is raised if model path does not exist."""
    non_existent = Path("/path/to/non_existent_model.joblib")
    with pytest.raises(FileNotFoundError, match="artifact not found"):
        HeartGuardPredictor(model_path=non_existent)


# ----------------------------------------------------------------------
# 2. Single Record Inference & Neutral Terminology
# ----------------------------------------------------------------------

def test_single_record_prediction_structure(predictor, valid_assessment_1):
    """Verify structured response schema using neutral dataset-class terminology."""
    res = predictor.predict_record(valid_assessment_1)

    assert isinstance(res, dict)
    assert "prediction_probability" in res
    assert "predicted_class" in res
    assert "threshold" in res
    assert "quality_flags" in res
    assert "features_processed" in res
    assert "model_metadata" in res
    assert "disclaimer" in res

    # Confirm removal of misleading clinical terminology
    assert "risk_score" not in res
    assert "risk_label" not in res

    assert 0.0 <= res["prediction_probability"] <= 1.0
    assert res["predicted_class"] in (0, 1)
    assert res["threshold"] == LOCKED_DECISION_THRESHOLD
    assert res["disclaimer"] == RESEARCH_DISCLAIMER
    assert res["model_metadata"]["model_sha256"] == EXPECTED_CHAMPION_SHA256


def test_decision_threshold_classification(predictor, valid_assessment_1, valid_assessment_2):
    """Confirm classification adheres to locked tau=0.50 threshold."""
    res_1 = predictor.predict_record(valid_assessment_1)
    res_2 = predictor.predict_record(valid_assessment_2)

    # Class 0 sample (probability < 0.50)
    assert res_1["prediction_probability"] < 0.50
    assert res_1["predicted_class"] == 0

    # Class 1 sample (probability >= 0.50)
    assert res_2["prediction_probability"] >= 0.50
    assert res_2["predicted_class"] == 1


def test_inference_determinism(predictor, valid_assessment_1):
    """Confirm multiple evaluations of identical inputs return identical results."""
    res1 = predictor.predict_record(valid_assessment_1)
    res2 = predictor.predict_record(valid_assessment_1)

    assert res1["prediction_probability"] == res2["prediction_probability"]
    assert res1["predicted_class"] == res2["predicted_class"]
    assert res1["features_processed"] == res2["features_processed"]


# ----------------------------------------------------------------------
# 3. Categorical Validation Hardening (Regression Tests)
# ----------------------------------------------------------------------

def test_reject_fractional_categorical_inputs(predictor, valid_assessment_1):
    """
    Fractional values in categorical/binary fields must be strictly rejected,
    not silently truncated via int().
    """
    fractional_cases = [
        ("gender", 1.5),
        ("cholesterol", 2.3),
        ("smoke", 0.5),
        ("gluc", 1.9),
        ("alco", 0.1),
        ("active", 0.9),
    ]

    for field, val in fractional_cases:
        rec = valid_assessment_1.copy()
        rec[field] = val
        with pytest.raises(ValidationError, match=f"'{field}' must be integer"):
            predictor.predict_record(rec)


def test_reject_non_finite_categorical_inputs(predictor, valid_assessment_1):
    """
    NaN, positive infinity, and negative infinity in categorical fields must
    raise ValidationError and prevent unhandled OverflowError.
    """
    non_finite_cases = [
        ("gender", float("inf")),
        ("gender", -float("inf")),
        ("gluc", float("nan")),
        ("cholesterol", float("inf")),
        ("smoke", float("nan")),
    ]

    for field, val in non_finite_cases:
        rec = valid_assessment_1.copy()
        rec[field] = val
        with pytest.raises(ValidationError, match=f"'{field}' must be integer"):
            predictor.predict_record(rec)


def test_preserve_valid_integer_categorical_domains(predictor, valid_assessment_1):
    """Confirm valid integer domains are accepted both as int and as float with zero fractional part."""
    rec = valid_assessment_1.copy()
    rec["gender"] = 2.0  # Float equivalent of 2
    rec["cholesterol"] = 3
    res = predictor.predict_record(rec)
    assert res["features_processed"]["gender"] == 2.0
    assert res["features_processed"]["cholesterol"] == 3.0


# ----------------------------------------------------------------------
# 4. Missing Physical Measurements & Imputation
# ----------------------------------------------------------------------

def test_explicit_null_single_measurement(predictor, valid_assessment_1):
    """
    When height, weight, ap_hi, or ap_lo is explicitly None or omitted,
    it must be flagged invalid/imputed and filled with the training median.
    """
    for field in OPTIONAL_MEASUREMENT_FEATURES:
        rec = valid_assessment_1.copy()
        rec[field] = None

        res = predictor.predict_record(rec)
        assert res["quality_flags"]["any_measurement_imputed"] is True
        assert res["features_processed"][field] is None
        assert 0.0 <= res["prediction_probability"] <= 1.0


def test_explicit_null_all_physical_measurements(predictor, valid_assessment_1):
    """
    When all 4 physical measurements are None, all derived features are null in snapshot
    and the pipeline cleanly median-imputes all 7 values.
    """
    rec = valid_assessment_1.copy()
    rec["height"] = None
    rec["weight"] = None
    rec["ap_hi"] = None
    rec["ap_lo"] = None

    res = predictor.predict_record(rec)
    flags = res["quality_flags"]

    assert flags["height_invalid"] is True
    assert flags["weight_invalid"] is True
    assert flags["sbp_invalid"] is True
    assert flags["dbp_invalid"] is True
    assert flags["any_measurement_imputed"] is True

    # Derived features based on null measurements must also be null in preprocessed snapshot
    assert res["features_processed"]["height"] is None
    assert res["features_processed"]["weight"] is None
    assert res["features_processed"]["ap_hi"] is None
    assert res["features_processed"]["ap_lo"] is None
    assert res["features_processed"]["bmi"] is None
    assert res["features_processed"]["pulse_pressure"] is None
    assert res["features_processed"]["map"] is None

    assert 0.0 <= res["prediction_probability"] <= 1.0
    assert res["predicted_class"] in (0, 1)


def test_missing_required_demographic_or_behavioral_fields_rejected(predictor, valid_assessment_1):
    """Confirm missing demographic or behavioral features raise ValidationError."""
    for field in REQUIRED_DEMOGRAPHIC_AND_BEHAVIORAL_FEATURES:
        rec = valid_assessment_1.copy()
        del rec[field]
        with pytest.raises(ValidationError, match="Missing required feature"):
            predictor.predict_record(rec)

        rec_none = valid_assessment_1.copy()
        rec_none[field] = None
        with pytest.raises(ValidationError, match="Missing required feature"):
            predictor.predict_record(rec_none)


# ----------------------------------------------------------------------
# 5. Age Handling & Normalization
# ----------------------------------------------------------------------

def test_age_in_years_vs_days_equivalence(predictor, valid_assessment_1):
    """Confirm age entered in years vs days produces identical normalized values and probabilities."""
    rec_years = valid_assessment_1.copy()
    rec_years["age"] = 50.0

    rec_days = valid_assessment_1.copy()
    rec_days["age"] = 50.0 * 365.25  # 18262.5 days

    res_years = predictor.predict_record(rec_years)
    res_days = predictor.predict_record(rec_days)

    assert abs(res_years["prediction_probability"] - res_days["prediction_probability"]) < 1e-6
    assert res_years["features_processed"]["age"] == 50.0
    assert res_days["features_processed"]["age"] == 50.0


def test_age_out_of_bounds_rejected(predictor, valid_assessment_1):
    """Confirm ages < 18 or > 120 years raise ValidationError."""
    # Underage
    rec_under = valid_assessment_1.copy()
    rec_under["age"] = 17.0
    with pytest.raises(ValidationError, match="between 18 and 120 years"):
        predictor.predict_record(rec_under)

    # Implausible age in years
    rec_over = valid_assessment_1.copy()
    rec_over["age"] = 125.0
    with pytest.raises(ValidationError, match="between 18 and 120 years"):
        predictor.predict_record(rec_over)

    # Implausible age in days (> 120 * 365.25 = 43830 days)
    rec_over_days = valid_assessment_1.copy()
    rec_over_days["age"] = 50000
    with pytest.raises(ValidationError, match="between 18 and 120 years"):
        predictor.predict_record(rec_over_days)

    # Non-finite age
    rec_nan_age = valid_assessment_1.copy()
    rec_nan_age["age"] = float("nan")
    with pytest.raises(ValidationError, match="'age' cannot be NaN or infinite"):
        predictor.predict_record(rec_nan_age)


# ----------------------------------------------------------------------
# 6. Physiological Anomaly Cleaning & Imputation
# ----------------------------------------------------------------------

def test_blood_pressure_relationship_anomaly_handling(predictor, valid_assessment_1):
    """
    When SBP <= DBP (unpaired invalid BP measurement), both SBP and DBP
    must be flagged invalid and replaced with median pipeline imputation.
    """
    rec = valid_assessment_1.copy()
    rec["ap_hi"] = 110.0
    rec["ap_lo"] = 120.0  # SBP <= DBP

    res = predictor.predict_record(rec)
    flags = res["quality_flags"]

    assert flags["bp_relationship_invalid"] is True
    assert flags["any_measurement_imputed"] is True
    # Imputed features show null in snapshot
    assert res["features_processed"]["ap_hi"] is None
    assert res["features_processed"]["ap_lo"] is None
    assert res["features_processed"]["pulse_pressure"] is None
    assert res["features_processed"]["map"] is None

    # Prediction succeeds gracefully via pipeline median imputer
    assert 0.0 <= res["prediction_probability"] <= 1.0


def test_height_and_weight_bounds_cleaning(predictor, valid_assessment_1):
    """
    Measurements outside physiological bounds are flagged and cleanly imputed.
    """
    rec = valid_assessment_1.copy()
    rec["height"] = 90.0  # Below 120 cm
    rec["weight"] = 300.0  # Above 250 kg

    res = predictor.predict_record(rec)
    flags = res["quality_flags"]

    assert flags["height_invalid"] is True
    assert flags["weight_invalid"] is True
    assert flags["any_measurement_imputed"] is True
    assert res["features_processed"]["height"] is None
    assert res["features_processed"]["weight"] is None
    assert res["features_processed"]["bmi"] is None

    # Model still returns clean prediction
    assert 0.0 <= res["prediction_probability"] <= 1.0


# ----------------------------------------------------------------------
# 7. Batch Inference & Equivalence
# ----------------------------------------------------------------------

def test_batch_prediction_list_of_dicts(predictor, valid_assessment_1, valid_assessment_2):
    """Confirm batch inference on a list of assessment dicts."""
    batch = [valid_assessment_1, valid_assessment_2]
    results = predictor.predict_batch(batch)

    assert len(results) == 2
    assert results[0]["predicted_class"] == 0
    assert results[1]["predicted_class"] == 1


def test_batch_prediction_dataframe_equivalence(predictor, valid_assessment_1, valid_assessment_2):
    """Confirm list-of-dicts and DataFrame inputs produce identical outputs."""
    batch_list = [valid_assessment_1, valid_assessment_2]
    df_batch = pd.DataFrame(batch_list)

    res_list = predictor.predict_batch(batch_list)
    res_df = predictor.predict_batch(df_batch)

    assert len(res_list) == len(res_df)
    for r1, r2 in zip(res_list, res_df):
        assert r1["prediction_probability"] == r2["prediction_probability"]
        assert r1["predicted_class"] == r2["predicted_class"]
        assert r1["features_processed"] == r2["features_processed"]


def test_empty_batch_returns_empty_list(predictor):
    """Confirm empty batch input returns empty list."""
    assert predictor.predict_batch([]) == []


def test_batch_validation_error_reports_index(predictor, valid_assessment_1):
    """Confirm batch errors clearly indicate the failing record index."""
    bad_rec = valid_assessment_1.copy()
    bad_rec["gender"] = 1.5

    batch = [valid_assessment_1, valid_assessment_1, bad_rec]
    with pytest.raises(ValidationError, match=r"Record \[2\]: 'gender' must be integer"):
        predictor.predict_batch(batch)


# ----------------------------------------------------------------------
# 8. Universal Entrypoint & Module Convenience Functions
# ----------------------------------------------------------------------

def test_universal_predict_dispatch(predictor, valid_assessment_1):
    """Confirm predictor.predict() dispatches dict to single and list to batch."""
    single = predictor.predict(valid_assessment_1)
    assert isinstance(single, dict)
    assert "prediction_probability" in single

    batch = predictor.predict([valid_assessment_1])
    assert isinstance(batch, list)
    assert len(batch) == 1

    df_batch = predictor.predict(pd.DataFrame([valid_assessment_1]))
    assert isinstance(df_batch, list)
    assert len(df_batch) == 1


def test_predict_target_convenience_function(valid_assessment_1):
    """Confirm module-level predict_target() and predict_risk() function identically."""
    res1 = predict_target(valid_assessment_1)
    res2 = predict_risk(valid_assessment_1)
    assert isinstance(res1, dict)
    assert "prediction_probability" in res1
    assert res1["threshold"] == LOCKED_DECISION_THRESHOLD
    assert res1["prediction_probability"] == res2["prediction_probability"]
