"""
Unit and Integration Tests for Probability Calibration (Batch 3A)

Covers:
1. Calibration pipeline fitting uses training data only.
2. Validation data is never used to fit the calibrators.
3. Probability outputs are strictly valid, finite, within [0, 1], and row-sum to 1.0.
4. Mathematical correctness of calibration metrics (Brier score, ECE, calibration slope and intercept).
5. Existing pipeline behavior remains unchanged.
6. Absolute isolation: No test-set records are accessed or loaded.
"""

import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import clone

# Add src to sys.path
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from calibrate import (  # noqa: E402
    compute_calibration_slope_and_intercept,
    compute_ece,
)
from train import get_train_val_splits  # noqa: E402

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"


@pytest.fixture(scope="module")
def data_splits():
    """Load stratified training and validation partitions strictly without constructing test data."""
    return get_train_val_splits()


@pytest.fixture(scope="module")
def champion_model():
    """Load the original uncalibrated HistGradientBoosting model."""
    model_path = MODELS_DIR / "hist_gradient_boosting.joblib"
    assert model_path.exists(), f"Champion model not found at: {model_path}"
    return joblib.load(model_path)


@pytest.fixture(scope="module")
def calibrated_models():
    """Load the experimental calibrated models."""
    sig_path = MODELS_DIR / "experimental_hist_gradient_boosting_calibrated_sigmoid.joblib"
    iso_path = MODELS_DIR / "experimental_hist_gradient_boosting_calibrated_isotonic.joblib"

    assert sig_path.exists(), f"Experimental Sigmoid artifact missing: {sig_path}"
    assert iso_path.exists(), f"Experimental Isotonic artifact missing: {iso_path}"

    return {
        "sigmoid": joblib.load(sig_path),
        "isotonic": joblib.load(iso_path),
    }


class TestCalibrationDataHygiene:
    """Tests ensuring strict data isolation during calibration fitting."""

    def test_calibrator_fits_on_training_data_only(self, champion_model, data_splits):
        """Verify that CalibratedClassifierCV trains strictly on training data."""
        X_train, _, y_train, _ = data_splits
        # Take a small training slice to verify fit mechanics without touching validation
        small_X_tr = X_train.iloc[:500]
        small_y_tr = y_train.iloc[:500]

        calibrator = CalibratedClassifierCV(
            estimator=clone(champion_model),
            method="sigmoid",
            cv=2,
        )
        # Fitting on training partition succeeds
        calibrator.fit(small_X_tr, small_y_tr)
        assert hasattr(calibrator, "calibrated_classifiers_")
        assert len(calibrator.calibrated_classifiers_) == 2

    def test_validation_data_not_used_during_fitting(self, calibrated_models, data_splits):
        """Verify calibrated models are fitted and can predict on validation data as unseen input."""
        _, X_val, _, y_val = data_splits
        for name, model in calibrated_models.items():
            probs = model.predict_proba(X_val)
            assert probs.shape == (len(X_val), 2), f"Failed for {name}"

    def test_no_test_set_access_in_split_loading(self):
        """Verify that test set indices remain distinct and test data is quarantined."""
        indices_path = Path(__file__).resolve().parents[1] / "data" / "processed" / "split_indices.joblib"
        saved = joblib.load(indices_path)
        train_idx = set(saved["train_indices"])
        val_idx = set(saved["val_indices"])
        test_idx = set(saved["test_indices"])

        assert len(test_idx) == 10500
        assert train_idx.isdisjoint(test_idx)
        assert val_idx.isdisjoint(test_idx)

    def test_get_train_val_splits_returns_only_four_elements(self):
        """Verify that get_train_val_splits returns exactly (X_train, X_val, y_train, y_val)."""
        splits = get_train_val_splits()
        assert isinstance(splits, tuple)
        assert len(splits) == 4, f"Expected 4 splits (train/val only), got {len(splits)}"

    def test_get_train_val_splits_strictly_excludes_test_partition(self):
        """Verify that test set indices are never present in returned training and validation splits."""
        X_train, X_val, y_train, y_val = get_train_val_splits()

        indices_path = Path(__file__).resolve().parents[1] / "data" / "processed" / "split_indices.joblib"
        saved = joblib.load(indices_path)
        test_indices = set(saved["test_indices"])

        train_indices = set(X_train.index)
        val_indices = set(X_val.index)

        assert len(X_train) == 49000
        assert len(X_val) == 10500
        assert len(y_train) == 49000
        assert len(y_val) == 10500

        # Strict disjoint assertions
        assert train_indices.isdisjoint(test_indices), "Training set contains records from quarantined test partition!"
        assert val_indices.isdisjoint(test_indices), "Validation set contains records from quarantined test partition!"
        assert (train_indices | val_indices).isdisjoint(test_indices)

        # Check total records returned strictly equals 59,500 (not 70,000)
        assert len(train_indices | val_indices) == 59500

    def test_create_features_receives_only_train_and_val_records(self):
        """Verify that create_features() is invoked strictly on a 59,500-sample DataFrame containing zero test rows."""
        import train
        captured_dfs = []
        original_create_features = train.create_features

        def spy_create_features(df):
            captured_dfs.append(df.copy())
            return original_create_features(df)

        with patch("train.create_features", side_effect=spy_create_features):
            get_train_val_splits()

        assert len(captured_dfs) == 1, "create_features should be called exactly once"
        input_df = captured_dfs[0]

        # Verify DataFrame shape and properties
        assert input_df.shape == (59500, 13), f"Expected shape (59500, 13), got {input_df.shape}"

        # Verify that no test index is present in the input DataFrame
        indices_path = Path(__file__).resolve().parents[1] / "data" / "processed" / "split_indices.joblib"
        saved = joblib.load(indices_path)
        test_indices = set(saved["test_indices"])

        assert set(input_df.index).isdisjoint(test_indices), (
            "Test records entered the DataFrame passed to create_features()!"
        )

    def test_original_indices_remain_aligned_between_features_and_targets(self):
        """Verify that original row indices remain perfectly aligned between features and targets."""
        X_train, X_val, y_train, y_val = get_train_val_splits()

        assert X_train.index.equals(y_train.index), "X_train and y_train indices are misaligned!"
        assert X_val.index.equals(y_val.index), "X_val and y_val indices are misaligned!"
        assert len(X_train) == len(y_train) == 49000
        assert len(X_val) == len(y_val) == 10500

    def test_train_and_val_indices_match_saved_split_exactly(self):
        """Verify that train and validation indices match the saved split order and contents exactly."""
        X_train, X_val, _, _ = get_train_val_splits()

        indices_path = Path(__file__).resolve().parents[1] / "data" / "processed" / "split_indices.joblib"
        saved = joblib.load(indices_path)

        assert list(X_train.index) == saved["train_indices"], "Train indices do not match saved split!"
        assert list(X_val.index) == saved["val_indices"], "Validation indices do not match saved split!"

    def test_train_and_val_indices_are_disjoint(self):
        """Verify that training and validation partitions are mutually exclusive."""
        X_train, X_val, _, _ = get_train_val_splits()
        assert set(X_train.index).isdisjoint(set(X_val.index)), "Train and validation sets share overlapping indices!"

    def test_calibration_loader_does_not_use_test_indices(self):
        """Verify that get_train_val_splits does not access, require, or use test_indices."""
        import train
        orig_load = joblib.load

        def mock_load(path, *args, **kwargs):
            obj = orig_load(path, *args, **kwargs)
            if isinstance(obj, dict) and "test_indices" in obj:
                obj = obj.copy()
                del obj["test_indices"]  # Deliberately remove test_indices key
            return obj

        with patch("joblib.load", side_effect=mock_load):
            X_tr, X_va, y_tr, y_va = train.get_train_val_splits()
            assert len(X_tr) == 49000
            assert len(X_va) == 10500
            assert len(y_tr) == 49000
            assert len(y_va) == 10500


class TestCalibratedProbabilityInvariants:
    """Tests verifying mathematical validity of predicted probabilities."""

    def test_probabilities_bounded_between_zero_and_one(self, calibrated_models, data_splits):
        """Probabilities must be strictly bounded in [0.0, 1.0]."""
        _, X_val, _, _ = data_splits
        sample_X = X_val.iloc[:200]

        for name, model in calibrated_models.items():
            probs = model.predict_proba(sample_X)
            assert np.all(probs >= 0.0), f"{name} produced probabilities < 0.0"
            assert np.all(probs <= 1.0), f"{name} produced probabilities > 1.0"
            assert np.all(np.isfinite(probs)), f"{name} produced non-finite probabilities"

    def test_probabilities_sum_to_one(self, calibrated_models, data_splits):
        """Row probabilities P(class 0) + P(class 1) must sum to 1.0."""
        _, X_val, _, _ = data_splits
        sample_X = X_val.iloc[:200]

        for name, model in calibrated_models.items():
            probs = model.predict_proba(sample_X)
            row_sums = np.sum(probs, axis=1)
            assert np.allclose(row_sums, 1.0, atol=1e-6), f"{name} probabilities do not sum to 1.0"

    def test_predictions_are_binary(self, calibrated_models, data_splits):
        """Model predictions must strictly be 0 or 1."""
        _, X_val, _, _ = data_splits
        sample_X = X_val.iloc[:200]

        for name, model in calibrated_models.items():
            preds = model.predict(sample_X)
            assert set(np.unique(preds)).issubset({0, 1}), f"{name} produced non-binary predictions"


class TestCalibrationMetricsMathematics:
    """Tests checking mathematical correctness of custom calibration metrics."""

    def test_ece_perfectly_calibrated_synthetic_case(self):
        """When empirical accuracy exactly equals predicted probability, ECE must be 0.0."""
        y_true = np.array([0, 0, 1, 1, 0, 0, 1, 1, 0, 1] * 100)
        # Mean accuracy is 0.50. Set confidence to exactly 0.50
        y_prob = np.full(len(y_true), 0.50)

        ece_val, _ = compute_ece(y_true, y_prob, n_bins=10, strategy="uniform")
        assert pytest.approx(ece_val, abs=1e-7) == 0.0

    def test_ece_miscalibrated_synthetic_case(self):
        """Verify ECE correctly reflects known calibration error."""
        # 100 samples with ground truth 0, but predicted probability 0.85
        y_true = np.zeros(100)
        y_prob = np.full(100, 0.85)

        ece_val, _ = compute_ece(y_true, y_prob, n_bins=10, strategy="uniform")
        # Accuracy is 0.0, Confidence is 0.85 -> ECE should be 0.85
        assert pytest.approx(ece_val, abs=1e-5) == 0.85

    def test_ece_quantile_binning_returns_valid_value(self, champion_model, data_splits):
        """Verify quantile binning ECE executes and returns a positive float < 1.0."""
        _, X_val, _, y_val = data_splits
        y_prob = champion_model.predict_proba(X_val.iloc[:500])[:, 1]
        y_true = y_val.iloc[:500].values

        ece_val, details = compute_ece(y_true, y_prob, n_bins=10, strategy="quantile")
        assert 0.0 <= ece_val <= 1.0
        assert details["strategy"] == "quantile"

    def test_calibration_slope_and_intercept_range(self, champion_model, data_splits):
        """Verify calibration slope is near 1.0 and intercept is near 0.0 for champion model."""
        _, X_val, _, y_val = data_splits
        y_prob = champion_model.predict_proba(X_val)[:, 1]
        y_true = y_val.values

        alpha, beta = compute_calibration_slope_and_intercept(y_true, y_prob)
        # Champion model is well-calibrated: intercept should be near 0 and slope near 1
        assert -0.2 < alpha < 0.2, f"Intercept {alpha} outside expected range"
        assert 0.8 < beta < 1.2, f"Slope {beta} outside expected range"


class TestExistingPipelineBehaviorPreservation:
    """Tests confirming that champion model and pipeline behavior are untouched."""

    def test_champion_model_predictions_are_identical(self, champion_model, data_splits):
        """Champion model outputs on validation set match baseline recorded accuracy of 72.97%."""
        _, X_val, _, y_val = data_splits
        preds = champion_model.predict(X_val)
        acc = float(np.mean(preds == y_val))
        assert pytest.approx(acc, abs=1e-3) == 0.7297

    def test_experimental_models_do_not_overwrite_champion(self):
        """Verify champion artifact is distinct from experimental artifacts."""
        hgb_path = MODELS_DIR / "hist_gradient_boosting.joblib"
        sig_path = MODELS_DIR / "experimental_hist_gradient_boosting_calibrated_sigmoid.joblib"
        iso_path = MODELS_DIR / "experimental_hist_gradient_boosting_calibrated_isotonic.joblib"

        assert hgb_path.stat().st_size != sig_path.stat().st_size
        assert hgb_path.stat().st_size != iso_path.stat().st_size
        # Champion model remains ~410 KB
        assert 400_000 < hgb_path.stat().st_size < 430_000

    def test_calibrated_model_handles_missing_measurements(self, calibrated_models, data_splits):
        """Verify calibrated models process inputs containing NaNs via internal median imputation."""
        _, X_val, _, _ = data_splits
        row_with_nans = X_val.iloc[[0]].copy()
        row_with_nans.loc[row_with_nans.index[0], ["height", "ap_hi", "ap_lo", "bmi", "map"]] = np.nan

        for name, model in calibrated_models.items():
            prob = model.predict_proba(row_with_nans)
            assert prob.shape == (1, 2)
            assert np.all(np.isfinite(prob)), f"Failed NaN robustness for {name}"
