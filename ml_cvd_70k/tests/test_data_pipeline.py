"""
HeartGuard AI - Data Pipeline Unit & Integration Tests (Phase B)

Tests data validation, preprocessing, outlier filtering, and feature engineering.
Uses synthetic test DataFrames for edge cases without modifying raw data.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Ensure src is importable
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from data_validation import ALLOWED_VALUES, DATA_PATH, REQUIRED_COLUMNS, validate_dataset
from feature_engineering import BASE_FEATURES, create_features
from preprocessing import clean_measurements, prepare_dataset


@pytest.fixture
def valid_sample_df() -> pd.DataFrame:
    """Fixture returning a valid, synthetic cardiovascular dataset matching raw schema."""
    return pd.DataFrame({
        "id": [1, 2, 3],
        "age": [18262.5, 20088.75, 21915.0],  # 50.0, 55.0, 60.0 years
        "gender": [1, 2, 1],
        "height": [165.0, 175.0, 160.0],
        "weight": [65.0, 80.0, 55.0],
        "ap_hi": [120.0, 130.0, 110.0],
        "ap_lo": [80.0, 85.0, 70.0],
        "cholesterol": [1, 2, 3],
        "gluc": [1, 1, 2],
        "smoke": [0, 1, 0],
        "alco": [0, 0, 1],
        "active": [1, 1, 0],
        "cardio": [0, 1, 1],
    })


# =====================================================================
# 1. DATA VALIDATION TESTS
# =====================================================================

class TestDataValidation:
    """Tests for raw schema validation and data integrity checks."""

    def test_real_dataset_exists_and_validates(self):
        """Confirm the actual project raw dataset exists and passes validation."""
        assert DATA_PATH.exists(), f"Raw dataset missing at: {DATA_PATH}"
        raw_df = pd.read_csv(DATA_PATH, sep=";")
        assert raw_df.shape == (70000, 13)
        assert validate_dataset(raw_df) is True

    def test_required_columns_present(self, valid_sample_df):
        """Confirm that a DataFrame with all required columns passes."""
        assert validate_dataset(valid_sample_df) is True

    def test_missing_required_column_fails(self, valid_sample_df):
        """Missing required columns must cause validation failure."""
        df_missing = valid_sample_df.drop(columns=["ap_hi"])
        assert validate_dataset(df_missing) is False

    def test_unexpected_column_fails(self, valid_sample_df):
        """Unexpected extra columns must trigger a schema violation."""
        df_unexpected = valid_sample_df.copy()
        df_unexpected["extra_column"] = 999
        assert validate_dataset(df_unexpected) is False

    def test_missing_values_detected(self, valid_sample_df):
        """Missing values in raw inputs must cause validation failure."""
        df_null = valid_sample_df.copy()
        df_null.loc[0, "weight"] = np.nan
        assert validate_dataset(df_null) is False

    def test_duplicate_ids_detected(self, valid_sample_df):
        """Duplicate primary keys in 'id' must cause validation failure."""
        df_dup = valid_sample_df.copy()
        df_dup.loc[1, "id"] = df_dup.loc[0, "id"]
        assert validate_dataset(df_dup) is False

    @pytest.mark.parametrize("column,invalid_value", [
        ("gender", 3),
        ("cholesterol", 0),
        ("cholesterol", 4),
        ("gluc", 5),
        ("smoke", 2),
        ("alco", -1),
        ("active", 9),
        ("cardio", 2),
    ])
    def test_invalid_categorical_values_fail(self, valid_sample_df, column, invalid_value):
        """Out-of-range categorical values must cause validation failure."""
        df_bad = valid_sample_df.copy()
        df_bad.loc[0, column] = invalid_value
        assert validate_dataset(df_bad) is False

    @pytest.mark.parametrize("bad_age_days", [-100, 365 * 125])
    def test_invalid_age_detected(self, valid_sample_df, bad_age_days):
        """Age values outside [0, 120 years] must trigger validation failure."""
        df_bad = valid_sample_df.copy()
        df_bad.loc[0, "age"] = bad_age_days
        assert validate_dataset(df_bad) is False


# =====================================================================
# 2. PREPROCESSING & MEASUREMENT CLEANING TESTS
# =====================================================================

class TestPreprocessing:
    """Tests for outlier invalidation, age conversion, and record preservation."""

    def test_age_converted_from_days_to_years(self, valid_sample_df):
        """Age in days must be divided by 365.25."""
        cleaned = clean_measurements(valid_sample_df)
        assert np.isclose(cleaned.loc[0, "age"], 50.0)
        assert np.isclose(cleaned.loc[1, "age"], 55.0)
        assert np.isclose(cleaned.loc[2, "age"], 60.0)

    def test_original_dataframe_is_not_modified(self, valid_sample_df):
        """Original input DataFrame must remain unchanged after cleaning."""
        orig_copy = valid_sample_df.copy(deep=True)
        _ = clean_measurements(valid_sample_df)
        pd.testing.assert_frame_equal(valid_sample_df, orig_copy)

    @pytest.mark.parametrize("height,should_be_valid", [
        (119.0, False),  # Below 120
        (120.0, True),   # Lower boundary
        (170.0, True),   # Normal
        (220.0, True),   # Upper boundary
        (221.0, False),  # Above 220
    ])
    def test_height_boundary_invalidation(self, valid_sample_df, height, should_be_valid):
        """Height < 120 or > 220 must be replaced with NaN."""
        df = valid_sample_df.copy()
        df.loc[0, "height"] = height
        cleaned = clean_measurements(df)
        if should_be_valid:
            assert cleaned.loc[0, "height"] == height
            assert cleaned.loc[0, "height_invalid"] == False
        else:
            assert np.isnan(cleaned.loc[0, "height"])
            assert cleaned.loc[0, "height_invalid"] == True

    @pytest.mark.parametrize("weight,should_be_valid", [
        (29.0, False),   # Below 30
        (30.0, True),    # Lower boundary
        (75.0, True),    # Normal
        (250.0, True),   # Upper boundary
        (251.0, False),  # Above 250
    ])
    def test_weight_boundary_invalidation(self, valid_sample_df, weight, should_be_valid):
        """Weight < 30 or > 250 must be replaced with NaN."""
        df = valid_sample_df.copy()
        df.loc[0, "weight"] = weight
        cleaned = clean_measurements(df)
        if should_be_valid:
            assert cleaned.loc[0, "weight"] == weight
            assert cleaned.loc[0, "weight_invalid"] == False
        else:
            assert np.isnan(cleaned.loc[0, "weight"])
            assert cleaned.loc[0, "weight_invalid"] == True

    @pytest.mark.parametrize("ap_hi,should_be_valid", [
        (69.0, False),   # Below 70
        (70.0, True),    # Lower boundary
        (120.0, True),   # Normal
        (250.0, True),   # Upper boundary
        (251.0, False),  # Above 250
    ])
    def test_systolic_bp_boundary_invalidation(self, valid_sample_df, ap_hi, should_be_valid):
        """ap_hi < 70 or > 250 must be replaced with NaN."""
        df = valid_sample_df.copy()
        df.loc[0, "ap_hi"] = ap_hi
        df.loc[0, "ap_lo"] = 50.0  # Keep ap_hi > ap_lo
        cleaned = clean_measurements(df)
        if should_be_valid:
            assert cleaned.loc[0, "ap_hi"] == ap_hi
            assert cleaned.loc[0, "sbp_invalid"] == False
        else:
            assert np.isnan(cleaned.loc[0, "ap_hi"])
            assert cleaned.loc[0, "sbp_invalid"] == True

    @pytest.mark.parametrize("ap_lo,should_be_valid", [
        (39.0, False),   # Below 40
        (40.0, True),    # Lower boundary
        (80.0, True),    # Normal
        (150.0, True),   # Upper boundary
        (151.0, False),  # Above 150
    ])
    def test_diastolic_bp_boundary_invalidation(self, valid_sample_df, ap_lo, should_be_valid):
        """ap_lo < 40 or > 150 must be replaced with NaN."""
        df = valid_sample_df.copy()
        df.loc[0, "ap_hi"] = 180.0  # Keep ap_hi > ap_lo
        df.loc[0, "ap_lo"] = ap_lo
        cleaned = clean_measurements(df)
        if should_be_valid:
            assert cleaned.loc[0, "ap_lo"] == ap_lo
            assert cleaned.loc[0, "dbp_invalid"] == False
        else:
            assert np.isnan(cleaned.loc[0, "ap_lo"])
            assert cleaned.loc[0, "dbp_invalid"] == True

    @pytest.mark.parametrize("sbp,dbp", [
        (120.0, 120.0),  # Equal (SBP == DBP)
        (100.0, 120.0),  # Inverted (SBP < DBP)
        (80.0, 90.0),    # Inverted
    ])
    def test_sbp_less_than_or_equal_to_dbp_invalidates_both(self, valid_sample_df, sbp, dbp):
        """When SBP <= DBP, both measurements cannot be trusted and must become NaN."""
        df = valid_sample_df.copy()
        df.loc[0, "ap_hi"] = sbp
        df.loc[0, "ap_lo"] = dbp
        cleaned = clean_measurements(df)
        assert np.isnan(cleaned.loc[0, "ap_hi"])
        assert np.isnan(cleaned.loc[0, "ap_lo"])
        assert cleaned.loc[0, "bp_relationship_invalid"] == True

    def test_prepare_dataset_removes_id_and_separates_target(self, valid_sample_df):
        """prepare_dataset must drop 'id', extract 'cardio' as target, and preserve length."""
        X, y, cleaned = prepare_dataset(valid_sample_df)
        assert "id" not in X.columns
        assert "cardio" not in X.columns
        assert len(y) == len(valid_sample_df)
        assert list(y) == [0, 1, 1]


# =====================================================================
# 3. FEATURE ENGINEERING TESTS
# =====================================================================

class TestFeatureEngineering:
    """Tests for derived feature formulas, shapes, and absence of target leakage."""

    def test_bmi_formula_hand_calculated(self, valid_sample_df):
        """
        Verify BMI formula: weight (kg) / (height (m))^2.
        Sample 0: weight=65 kg, height=165 cm -> height=1.65 m
        BMI = 65 / (1.65^2) = 65 / 2.7225 = 23.8751147...
        """
        X, _, _ = create_features(valid_sample_df)
        expected_bmi = 65.0 / ((165.0 / 100.0) ** 2)
        assert np.isclose(X.loc[0, "bmi"], expected_bmi, rtol=1e-5)

    def test_pulse_pressure_formula_hand_calculated(self, valid_sample_df):
        """
        Verify pulse pressure formula: ap_hi - ap_lo.
        Sample 0: ap_hi=120, ap_lo=80 -> Pulse Pressure = 40.0.
        """
        X, _, _ = create_features(valid_sample_df)
        assert np.isclose(X.loc[0, "pulse_pressure"], 40.0)
        assert np.isclose(X.loc[1, "pulse_pressure"], 45.0)

    def test_mean_arterial_pressure_formula_hand_calculated(self, valid_sample_df):
        """
        Verify MAP formula: (ap_hi + 2 * ap_lo) / 3.
        Sample 0: (120 + 2 * 80) / 3 = 280 / 3 = 93.3333...
        """
        X, _, _ = create_features(valid_sample_df)
        expected_map = (120.0 + 2 * 80.0) / 3.0
        assert np.isclose(X.loc[0, "map"], expected_map, rtol=1e-5)

    def test_feature_engineering_output_columns_and_dimensions(self, valid_sample_df):
        """Features must have exactly 14 columns matching expected names."""
        X, y, audit_df = create_features(valid_sample_df)
        expected_cols = [
            "age", "gender", "height", "weight", "ap_hi", "ap_lo",
            "cholesterol", "gluc", "smoke", "alco", "active",
            "bmi", "pulse_pressure", "map",
        ]
        assert list(X.columns) == expected_cols
        assert X.shape == (3, 14)
        assert len(y) == 3

    def test_missing_values_propagate_to_derived_features(self, valid_sample_df):
        """If base measurements are missing, derived features must also be NaN."""
        df = valid_sample_df.copy()
        # Invalid height causes NaN in height and bmi
        df.loc[0, "height"] = 50.0  # Invalid
        # Invalid BP relationship causes NaN in ap_hi, ap_lo, pulse_pressure, and map
        df.loc[1, "ap_hi"] = 100.0
        df.loc[1, "ap_lo"] = 120.0  # Inverted SBP < DBP

        X, _, _ = create_features(df)
        assert np.isnan(X.loc[0, "height"])
        assert np.isnan(X.loc[0, "bmi"])
        assert np.isnan(X.loc[1, "ap_hi"])
        assert np.isnan(X.loc[1, "ap_lo"])
        assert np.isnan(X.loc[1, "pulse_pressure"])
        assert np.isnan(X.loc[1, "map"])

    def test_no_audit_flags_in_model_features(self, valid_sample_df):
        """Audit flags must be excluded from predictive feature matrix X."""
        X, _, _ = create_features(valid_sample_df)
        forbidden = [
            "height_invalid",
            "weight_invalid",
            "sbp_invalid",
            "dbp_invalid",
            "bp_relationship_invalid",
            "id",
            "cardio",
        ]
        for col in forbidden:
            assert col not in X.columns, f"Forbidden column found in X: {col}"
