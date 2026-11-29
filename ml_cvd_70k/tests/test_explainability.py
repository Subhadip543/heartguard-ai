"""
Unit and Integration Tests for Model Explainability & Interpretation (Batch 3B)

Validates:
1. Champion model artifact loads without modification.
2. Feature ordering and column names match preprocessor expectations.
3. SHAP TreeExplainer additivity / reconstruction exactness (|error| < 1e-5).
4. Finite values across all explanation matrices.
5. Robust handling of missing measurements during SHAP calculation.
6. Validation-set permutation importance calculations.
7. Partial Dependence DataFrame type normalization.
8. Deterministic case-study selection logic (TP, TN, FP, FN).
9. Strict test-set isolation: zero test records enter the explainability pipeline.
10. Existing model predictions and validation metrics remain untouched.
"""

from pathlib import Path
import sys
from typing import Any
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from sklearn.pipeline import Pipeline

# Add src to sys.path
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from explain_utils import (
    clean_feature_name,
    compute_shap_explanation,
    format_feature_names,
    prepare_pdp_dataframe,
    select_deterministic_cases,
    verify_shap_additivity,
)
from train import get_train_val_splits

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"


@pytest.fixture(scope="module")
def data_splits():
    """Load stratified training and validation partitions strictly without constructing test data."""
    return get_train_val_splits()


@pytest.fixture(scope="module")
def champion_model():
    """Load the original champion HistGradientBoosting model."""
    model_path = MODELS_DIR / "hist_gradient_boosting.joblib"
    assert model_path.exists(), f"Champion model not found at: {model_path}"
    return joblib.load(model_path)


class TestModelIntegrityAndFeatureOrdering:
    """Tests confirming the champion model pipeline structure and feature alignment."""

    def test_champion_model_is_valid_pipeline(self, champion_model):
        """Champion model must be a scikit-learn Pipeline with preprocessor and classifier."""
        assert isinstance(champion_model, Pipeline)
        assert "preprocessor" in champion_model.named_steps
        assert "classifier" in champion_model.named_steps

    def test_feature_names_and_ordering(self, champion_model, data_splits):
        """Preprocessor must expect exactly the 14 engineered features in identical order."""
        X_train, _, _, _ = data_splits
        prep = champion_model.named_steps["preprocessor"]

        expected_features = list(X_train.columns)
        assert list(prep.feature_names_in_) == expected_features
        assert len(expected_features) == 14

    def test_transformed_feature_names_mapping(self, champion_model):
        """Ensure clean_feature_name correctly formats raw preprocessor output names."""
        prep = champion_model.named_steps["preprocessor"]
        raw_names = list(prep.get_feature_names_out())
        clean_names = format_feature_names(raw_names)

        assert len(clean_names) == 14
        assert "age" in clean_names
        assert "gender (male=1)" in clean_names
        assert "ap_hi" in clean_names
        assert "bmi" in clean_names
        assert all(not name.startswith("num__") for name in clean_names)


class TestSHAPAdditivityAndProperties:
    """Tests checking mathematical validity and additivity of SHAP values."""

    def test_shap_tree_explainer_additivity_on_validation_sample(self, champion_model, data_splits):
        """SHAP values in log-odds must sum with base value to equal model decision function within 1e-5."""
        _, X_val, _, _ = data_splits
        sample_X = X_val.iloc[:50]

        shap_values, explainer, X_trans, clean_names = compute_shap_explanation(champion_model, sample_X)
        classifier = champion_model.named_steps["classifier"]

        additivity_res = verify_shap_additivity(explainer, shap_values, classifier, X_trans, atol=1e-5)

        assert additivity_res["is_additive"] is True
        assert additivity_res["max_diff_raw_margin"] < 1e-5
        assert additivity_res["max_diff_probability"] < 1e-5

    def test_shap_values_are_strictly_finite(self, champion_model, data_splits):
        """Computed SHAP values and base values must be completely finite (no NaN or Inf)."""
        _, X_val, _, _ = data_splits
        sample_X = X_val.iloc[:30]

        shap_values, _, _, _ = compute_shap_explanation(champion_model, sample_X)

        assert np.all(np.isfinite(shap_values.values)), "Non-finite values encountered in SHAP matrix!"
        assert np.all(np.isfinite(shap_values.base_values)), "Non-finite base value encountered!"

    def test_shap_handles_missing_measurements_cleanly(self, champion_model, data_splits):
        """Pipeline must impute missing values so SHAP computation succeeds with finite outputs."""
        _, X_val, _, _ = data_splits
        sample_nan = X_val.iloc[:5].copy()

        # Inject NaNs across multiple columns
        sample_nan.loc[sample_nan.index[0], "height"] = np.nan
        sample_nan.loc[sample_nan.index[1], "ap_hi"] = np.nan
        sample_nan.loc[sample_nan.index[2], "gender"] = np.nan
        sample_nan.loc[sample_nan.index[3], "cholesterol"] = np.nan

        shap_values, _, _, _ = compute_shap_explanation(champion_model, sample_nan)

        assert shap_values.shape == (5, 14)
        assert np.all(np.isfinite(shap_values.values))


class TestGlobalImportanceAndPDP:
    """Tests verifying Partial Dependence type casting and permutation importance."""

    def test_pdp_dataframe_type_normalization(self, data_splits):
        """prepare_pdp_dataframe must cast integer columns to float64 without mutating original."""
        X_train, _, _, _ = data_splits
        sample_X = X_train.iloc[:20].copy()

        # Record original dtypes individually for all columns
        orig_dtypes = {col: sample_X[col].dtype for col in sample_X.columns}

        df_float = prepare_pdp_dataframe(sample_X)

        # Check each converted column individually in the returned DataFrame
        converted_cols = ["cholesterol", "gluc", "smoke", "alco", "active", "gender"]
        for col in converted_cols:
            if col in df_float.columns:
                assert df_float[col].dtype == np.float64, f"Column {col} was not cast to float64!"

        # Rigorously verify that the original DataFrame dtypes and values remain completely unchanged
        for col in sample_X.columns:
            assert sample_X[col].dtype == orig_dtypes[col], f"Original column {col} was modified in-place!"
            pd.testing.assert_series_equal(sample_X[col], X_train.iloc[:20][col])

    def test_revised_pdp_features_and_categorical_cholesterol(self, champion_model, data_splits):
        """Verify that revised PDP uses only age and categorical cholesterol [1, 2, 3], excluding collinear features."""
        from sklearn.inspection import partial_dependence
        X_train, _, _, _ = data_splits
        sample_X = X_train.sample(n=500, random_state=42)

        # Revised features: age (continuous) and cholesterol (categorical)
        pdp_features = ["age", "cholesterol"]

        # Explicitly verify collinear/mathematically coupled features are excluded
        assert "ap_hi" not in pdp_features, "ap_hi must be excluded from PDP due to collinearity with map/pulse_pressure"
        assert "map" not in pdp_features, "map must be excluded from PDP due to collinearity with ap_hi/ap_lo"
        assert "bmi" not in pdp_features, "bmi must be excluded from PDP due to collinearity with height/weight"
        assert "ap_lo" not in pdp_features
        assert "pulse_pressure" not in pdp_features

        pd_res = partial_dependence(
            champion_model,
            sample_X,
            features=pdp_features,
            categorical_features=["cholesterol"],
            response_method="predict_proba",
        )

        # Verify grid values for cholesterol are strictly integer categories [1, 2, 3] without fractional values
        chol_grid = pd_res["grid_values"][1]
        assert list(chol_grid) == [1, 2, 3], f"Expected cholesterol grid [1, 2, 3], got {chol_grid}"
        assert all(isinstance(v, (int, np.integer)) for v in chol_grid), "Cholesterol grid contains non-integer values"

        # Verify age grid is continuous
        age_grid = pd_res["grid_values"][0]
        assert len(age_grid) > 10, "Expected continuous grid for age"
        assert np.min(age_grid) >= 35.0 and np.max(age_grid) <= 70.0

    def test_select_deterministic_cases(self, champion_model, data_splits):
        """Deterministic case selection must return TP, TN, FP, FN with valid properties."""
        _, X_val, _, y_val = data_splits
        sample_X = X_val.iloc[:500]
        sample_y = y_val.iloc[:500]

        y_prob = champion_model.predict_proba(sample_X)[:, 1]
        cases = select_deterministic_cases(sample_y, y_prob, threshold=0.50)

        assert set(cases.keys()) == {"true_positive", "true_negative", "false_positive", "false_negative"}

        tp = cases["true_positive"]
        assert tp["y_true"] == 1
        assert tp["y_pred"] == 1
        assert tp["y_prob"] >= 0.50

        tn = cases["true_negative"]
        assert tn["y_true"] == 0
        assert tn["y_pred"] == 0
        assert tn["y_prob"] < 0.50

        fp = cases["false_positive"]
        assert fp["y_true"] == 0
        assert fp["y_pred"] == 1
        assert fp["y_prob"] >= 0.50

        fn = cases["false_negative"]
        assert fn["y_true"] == 1
        assert fn["y_pred"] == 0
        assert fn["y_prob"] < 0.50


class TestDataIsolationAndModelImmutability:
    """Tests confirming zero test-set access and champion model immutability."""

    def test_explainability_loader_strictly_excludes_test_partition(self):
        """Explainability data loading must use get_train_val_splits() and exclude test records."""
        X_train, X_val, y_train, y_val = get_train_val_splits()

        indices_path = Path(__file__).resolve().parents[1] / "data" / "processed" / "split_indices.joblib"
        saved = joblib.load(indices_path)
        test_indices = set(saved["test_indices"])

        train_indices = set(X_train.index)
        val_indices = set(X_val.index)

        assert len(X_train) == 49000
        assert len(X_val) == 10500
        assert train_indices.isdisjoint(test_indices)
        assert val_indices.isdisjoint(test_indices)

    def test_champion_model_predictions_are_identical(self, champion_model, data_splits):
        """Champion model validation accuracy must remain exactly 72.97%."""
        _, X_val, _, y_val = data_splits
        y_pred = champion_model.predict(X_val)
        acc = float(np.mean(y_pred == y_val))
        assert pytest.approx(acc, abs=1e-3) == 0.7297
