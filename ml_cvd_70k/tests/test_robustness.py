"""
Tests for Batch 3C: Robustness, Sensitivity, Error Analysis, and Data Isolation

Validates:
1. Missing feature handling across numerical and categorical features.
2. Prediction output invariants (probability bounds, binary classes).
3. Input DataFrame immutability during sensitivity evaluations.
4. Error analysis partition exactness.
5. Strict test-set isolation (test row indices may exist in split metadata, but records excluded from feature engineering, evaluation, and robustness; feature/target data not materialized).
6. Champion model artifact immutability via SHA-256 hash check.
"""

import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

# Local imports
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from error_analysis import (
    categorize_validation_predictions,
    compute_error_proportions,
)
from feature_engineering import create_features
from preprocessing import clean_measurements
from robustness import evaluate_perturbation, recompute_derived_features
from train import get_train_val_splits

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHAMPION_MODEL_PATH = PROJECT_ROOT / "models" / "hist_gradient_boosting.joblib"
EXPECTED_CHAMPION_HASH = "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"


@pytest.fixture(scope="module")
def champion_pipeline():
    """Load champion model artifact."""
    assert CHAMPION_MODEL_PATH.exists(), f"Champion model missing at {CHAMPION_MODEL_PATH}"
    return joblib.load(CHAMPION_MODEL_PATH)


@pytest.fixture(scope="module")
def validation_data():
    """Load validation partition strictly via get_train_val_splits."""
    _, X_val, _, y_val = get_train_val_splits()
    return X_val, y_val


class TestPipelineMissingFeatureHandling:
    """Validate that the frozen pipeline safely handles missing measurements."""

    def test_missing_single_numerical_features(self, champion_pipeline, validation_data):
        """Setting any individual numerical feature to NaN must not crash and produce valid probabilities."""
        X_val, _ = validation_data
        sample_X = X_val.iloc[:100].copy()

        num_features = ["age", "height", "weight", "ap_hi", "ap_lo", "cholesterol", "gluc", "smoke", "alco", "active", "bmi", "pulse_pressure", "map"]
        for feat in num_features:
            test_df = sample_X.copy()
            test_df[feat] = np.nan

            probs = champion_pipeline.predict_proba(test_df)[:, 1]
            assert len(probs) == 100
            assert np.all(np.isfinite(probs)), f"NaN probability generated when {feat} is missing"
            assert np.all((probs >= 0.0) & (probs <= 1.0))

    def test_missing_categorical_feature(self, champion_pipeline, validation_data):
        """Setting gender to NaN must produce valid probabilities via most_frequent imputation."""
        X_val, _ = validation_data
        sample_X = X_val.iloc[:100].copy()
        sample_X["gender"] = np.nan

        probs = champion_pipeline.predict_proba(sample_X)[:, 1]
        assert len(probs) == 100
        assert np.all(np.isfinite(probs))
        assert np.all((probs >= 0.0) & (probs <= 1.0))

    def test_simultaneous_grouped_missingness(self, champion_pipeline, validation_data):
        """Setting entire feature groups to NaN must be handled cleanly by ColumnTransformer imputers."""
        X_val, _ = validation_data
        sample_X = X_val.iloc[:100].copy()

        # Missing all blood pressure
        sample_X[["ap_hi", "ap_lo", "map", "pulse_pressure"]] = np.nan
        probs = champion_pipeline.predict_proba(sample_X)[:, 1]
        assert np.all(np.isfinite(probs))

        # Missing all anthropometrics as well
        sample_X[["height", "weight", "bmi"]] = np.nan
        probs2 = champion_pipeline.predict_proba(sample_X)[:, 1]
        assert np.all(np.isfinite(probs2))


class TestPredictionOutputInvariantsAndImmutability:
    """Validate prediction bounds and strict immutability of inputs."""

    def test_prediction_output_bounds(self, champion_pipeline, validation_data):
        """Predictions must be binary and probabilities strictly bounded in [0, 1]."""
        X_val, _ = validation_data
        sample_X = X_val.iloc[:200]

        preds = champion_pipeline.predict(sample_X)
        proba = champion_pipeline.predict_proba(sample_X)

        assert set(np.unique(preds)).issubset({0, 1})
        assert proba.shape == (200, 2)
        assert np.all(proba >= 0.0) and np.all(proba <= 1.0)
        assert np.allclose(np.sum(proba, axis=1), 1.0, atol=1e-12)

    def test_input_dataframe_immutability(self, champion_pipeline, validation_data):
        """Perturbation evaluation must never alter original validation DataFrame."""
        X_val, _ = validation_data
        orig_copy = X_val.iloc[:100].copy(deep=True)
        eval_copy = X_val.iloc[:100].copy(deep=True)

        base_probs = champion_pipeline.predict_proba(eval_copy)[:, 1]
        base_preds = (base_probs >= 0.50).astype(int)

        # Run perturbation evaluation on a temporary copy
        pert_copy = eval_copy.copy(deep=True)
        pert_copy["ap_hi"] = 180.0

        _ = evaluate_perturbation(
            model=champion_pipeline,
            X_perturbed=pert_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name="Test Immutability",
            feature_or_group="ap_hi",
            perturbation_type="test",
        )

        pd.testing.assert_frame_equal(eval_copy, orig_copy, check_exact=True)


class TestErrorAnalysisIntegrity:
    """Validate mathematical properties of error categorization."""

    def test_error_quadrant_partition_exactness(self, champion_pipeline, validation_data):
        """Quadrant counts must exactly sum to the total sample size with disjoint sets."""
        X_val, y_val = validation_data
        sample_X = X_val.iloc[:500]
        sample_y = y_val.iloc[:500]

        probs = champion_pipeline.predict_proba(sample_X)[:, 1]
        df_cat = categorize_validation_predictions(sample_y, probs, threshold=0.50)

        proportions = compute_error_proportions(df_cat)
        counts = proportions["quadrant_counts"]

        total_quad = counts["true_positive"] + counts["true_negative"] + counts["false_positive"] + counts["false_negative"]
        assert total_quad == len(sample_X) == 500
        assert proportions["total_correct"] + proportions["total_errors"] == 500


class TestDataIsolationAndModelImmutability:
    """Validate that Batch 3C complies with strict test isolation and model artifact immutability."""

    def test_loader_strictly_excludes_test_partition(self):
        """Confirm that get_train_val_splits() returns strictly train and validation data."""
        X_train, X_val, y_train, y_val = get_train_val_splits()

        assert X_train.shape[0] == 49000
        assert X_val.shape[0] == 10500
        assert len(y_train) == 49000
        assert len(y_val) == 10500

        # Assert disjoint indices
        train_idx = set(X_train.index)
        val_idx = set(X_val.index)
        assert len(train_idx.intersection(val_idx)) == 0

    def test_champion_model_artifact_is_immutable(self):
        """Assert champion model artifact hash has not changed."""
        with open(CHAMPION_MODEL_PATH, "rb") as f:
            current_hash = hashlib.sha256(f.read()).hexdigest()

        assert current_hash == EXPECTED_CHAMPION_HASH, (
            f"Champion model SHA-256 hash mismatch! Expected {EXPECTED_CHAMPION_HASH}, got {current_hash}"
        )


class TestDerivedFeatureConsistencyAndStressTesting:
    """Validate mathematical coupling of derived features and data quality handling."""

    def test_derived_feature_recomputation_on_perturbation(self):
        """Verify bmi, pulse_pressure, and map recomputation upon raw feature changes."""
        df = pd.DataFrame({
            "height": [160.0, 180.0],
            "weight": [64.0, 90.0],
            "ap_hi": [120.0, 140.0],
            "ap_lo": [80.0, 90.0],
            "bmi": [0.0, 0.0],
            "pulse_pressure": [0.0, 0.0],
            "map": [0.0, 0.0],
        })

        recomputed = recompute_derived_features(df)

        # Expected BMI: 64 / (1.6^2) = 25.0; 90 / (1.8^2) = 27.7778
        assert np.isclose(recomputed.loc[0, "bmi"], 25.0, atol=1e-3)
        assert np.isclose(recomputed.loc[1, "bmi"], 90.0 / (1.8 ** 2), atol=1e-3)

        # Expected Pulse Pressure: 120 - 80 = 40; 140 - 90 = 50
        assert np.isclose(recomputed.loc[0, "pulse_pressure"], 40.0, atol=1e-3)
        assert np.isclose(recomputed.loc[1, "pulse_pressure"], 50.0, atol=1e-3)

        # Expected MAP: (120 + 160)/3 = 93.333; (140 + 180)/3 = 106.667
        assert np.isclose(recomputed.loc[0, "map"], (120.0 + 160.0) / 3.0, atol=1e-3)
        assert np.isclose(recomputed.loc[1, "map"], (140.0 + 180.0) / 3.0, atol=1e-3)

    def test_blood_pressure_inversion_derived_consistency(self, validation_data):
        """Inverting SBP and DBP with derived recomputation must produce strictly negative pulse pressure."""
        X_val, _ = validation_data
        sample = X_val.iloc[:50].copy()

        # Swap SBP and DBP
        sample["ap_hi"], sample["ap_lo"] = X_val.iloc[:50]["ap_lo"], X_val.iloc[:50]["ap_hi"]
        inverted = recompute_derived_features(sample)

        # Pulse pressure must be strictly negative for all records where measurements are valid
        valid_pp = inverted["pulse_pressure"].dropna()
        assert len(valid_pp) > 0
        assert (valid_pp < 0).all(), "Inverted blood pressure must yield negative pulse pressure"
        # MAP must equal (ap_lo + 2 * ap_hi) / 3
        expected_map = (sample["ap_hi"] + 2.0 * sample["ap_lo"]) / 3.0
        pd.testing.assert_series_equal(inverted["map"], expected_map, check_names=False, check_exact=False, rtol=1e-5)

    def test_invalid_blood_pressure_preprocessing_path(self, champion_pipeline):
        """Verify that clean_measurements sets inverted BP to NaN and pipeline predicts cleanly."""
        raw_synthetic = pd.DataFrame({
            "id": [1, 2],
            "age": [18000, 20000],
            "gender": [1, 2],
            "height": [165, 175],
            "weight": [70.0, 80.0],
            "ap_hi": [80.0, 70.0],   # Inverted SBP < DBP
            "ap_lo": [120.0, 110.0], # DBP > SBP
            "cholesterol": [1, 2],
            "gluc": [1, 1],
            "smoke": [0, 1],
            "alco": [0, 0],
            "active": [1, 1],
            "cardio": [0, 1],
        })

        cleaned = clean_measurements(raw_synthetic)
        assert cleaned.loc[0, "bp_relationship_invalid"] == True
        assert cleaned.loc[1, "bp_relationship_invalid"] == True
        assert np.isnan(cleaned.loc[0, "ap_hi"])
        assert np.isnan(cleaned.loc[0, "ap_lo"])

        # Create model features
        X, _, _ = create_features(raw_synthetic)
        assert np.isnan(X.loc[0, "ap_hi"])
        assert np.isnan(X.loc[0, "ap_lo"])
        assert np.isnan(X.loc[0, "pulse_pressure"])
        assert np.isnan(X.loc[0, "map"])

        # Predict through frozen pipeline (SimpleImputer handles NaNs)
        probs = champion_pipeline.predict_proba(X)[:, 1]
        assert len(probs) == 2
        assert np.all(np.isfinite(probs))
        assert np.all((probs >= 0.0) & (probs <= 1.0))


class TestReportAndJsonNumericalConsistency:
    """Validate numerical reconciliation between BATCH3C_ROBUSTNESS_METRICS.json and report."""

    def test_report_and_json_numerical_consistency(self):
        """Assert exact numerical match between JSON metrics and generated Markdown report."""
        reports_dir = PROJECT_ROOT / "reports"
        json_path = reports_dir / "BATCH3C_ROBUSTNESS_METRICS.json"
        report_path = reports_dir / "BATCH3C_ROBUSTNESS_REPORT.md"

        assert json_path.exists(), f"JSON metrics missing at {json_path}"
        assert report_path.exists(), f"Markdown report missing at {report_path}"

        with open(json_path) as f:
            metrics = json.load(f)

        with open(report_path) as f:
            report_text = f.read()

        # 1. Check SBP missingness signed shift in Case 1
        c1 = metrics["sbp_missingness_comparison"]["case_1_ap_hi_alone_unupdated"]
        signed_shift_str = f"{c1['mean_prob_shift_signed']:+.5f}"
        assert signed_shift_str in report_text, (
            f"Signed shift {signed_shift_str} from JSON not found in report"
        )

        # 2. Check SBP missingness mean |dP| in Case 1
        mean_abs_str = f"{c1['mean_abs_prob_change']:.4f}"
        assert mean_abs_str in report_text, (
            f"Mean |dP| {mean_abs_str} from JSON not found in report"
        )

        # 3. Check SBP missingness flip count
        flips_c1_str = f"{c1['prediction_flips_count']:,}"
        assert flips_c1_str in report_text, (
            f"Flip count {flips_c1_str} from JSON not found in report"
        )

        # 4. Check Age missingness flip count
        age_missing = next(m for m in metrics["missingness_sensitivity"] if m["feature_or_group"] == "age")
        age_flips_str = f"{age_missing['prediction_flips_count']:,}"
        assert age_flips_str in report_text, (
            f"Age missingness flips {age_flips_str} from JSON not found in report"
        )

        # 5. Check Gender ROC-AUC difference and CI
        gender_diff = metrics["subgroup_analysis"]["gender_roc_auc_difference"]
        obs_diff_str = f"{gender_diff['observed_difference']:+.5f}"
        ci_low_str = f"{gender_diff['ci_lower']:+.5f}"
        ci_high_str = f"{gender_diff['ci_upper']:+.5f}"
        assert obs_diff_str in report_text, f"Gender diff {obs_diff_str} not in report"
        assert ci_low_str in report_text, f"Gender CI low {ci_low_str} not in report"
        assert ci_high_str in report_text, f"Gender CI high {ci_high_str} not in report"

        # 6. Check Overall Validation ROC-AUC
        overall_auc = metrics["subgroup_analysis"]["overall"]["metrics"]["roc_auc"]
        overall_auc_str = f"{overall_auc:.4f}"
        assert overall_auc_str in report_text, f"Overall AUC {overall_auc_str} not in report"

        # 7. Check Age 60+ metrics
        age_60_metrics = metrics["subgroup_analysis"]["age_60_plus"]["metrics"]
        assert f"{age_60_metrics['recall']*100:.2f}" in report_text
        assert f"{age_60_metrics['specificity']*100:.2f}" in report_text
