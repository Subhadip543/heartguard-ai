"""
HeartGuard AI - Model Pipeline Unit & Integration Tests (Phase C)

Tests loading, prediction, probability calibration sanity, missing value resilience,
schema enforcement, and serialization stability for all saved model artifacts:
1. logistic_regression_baseline.joblib
2. random_forest_baseline.joblib
3. logistic_regression_tuned.joblib
4. random_forest_tuned.joblib
5. hist_gradient_boosting.joblib
"""

import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

# Ensure src is importable
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"

MODEL_FILENAMES = [
    "logistic_regression_baseline.joblib",
    "random_forest_baseline.joblib",
    "logistic_regression_tuned.joblib",
    "random_forest_tuned.joblib",
    "hist_gradient_boosting.joblib",
]


@pytest.fixture
def sample_feature_input() -> pd.DataFrame:
    """Fixture providing a valid 4-row feature input DataFrame matching create_features() output."""
    return pd.DataFrame({
        "age": [50.0, 55.0, 48.0, 62.0],
        "gender": [1, 2, 1, 2],
        "height": [165.0, 175.0, 158.0, 180.0],
        "weight": [65.0, 80.0, 52.0, 95.0],
        "ap_hi": [120.0, 135.0, 115.0, 150.0],
        "ap_lo": [80.0, 85.0, 75.0, 95.0],
        "cholesterol": [1, 2, 1, 3],
        "gluc": [1, 1, 1, 2],
        "smoke": [0, 1, 0, 1],
        "alco": [0, 0, 0, 1],
        "active": [1, 1, 1, 0],
        "bmi": [23.875, 26.122, 20.830, 29.321],
        "pulse_pressure": [40.0, 50.0, 40.0, 55.0],
        "map": [93.333, 101.667, 88.333, 113.333],
    })


# =====================================================================
# 1. MODEL ARTIFACT EXISTENCE & LOADING TESTS
# =====================================================================

class TestModelArtifactLoading:
    """Tests confirming all saved artifacts exist and load cleanly with joblib."""

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_model_artifact_exists_and_loads(self, filename):
        """Confirm model artifact file exists on disk and deserializes via joblib."""
        artifact_path = MODELS_DIR / filename
        assert artifact_path.exists(), f"Model artifact missing at: {artifact_path}"
        pipeline = joblib.load(artifact_path)
        assert hasattr(pipeline, "predict"), f"Loaded object {filename} lacks predict method"
        assert hasattr(pipeline, "predict_proba"), f"Loaded object {filename} lacks predict_proba method"


# =====================================================================
# 2. INFERENCE, SHAPE & PROBABILITY SANITY TESTS
# =====================================================================

class TestModelInference:
    """Tests verifying predictions, output shapes, and probability bounds."""

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_predict_and_proba_output_shapes(self, filename, sample_feature_input):
        """Pipeline must produce shape (N,) for predict and (N, 2) for predict_proba."""
        pipeline = joblib.load(MODELS_DIR / filename)
        preds = pipeline.predict(sample_feature_input)
        probs = pipeline.predict_proba(sample_feature_input)

        n_samples = len(sample_feature_input)
        assert preds.shape == (n_samples,)
        assert probs.shape == (n_samples, 2)

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_class_predictions_are_binary(self, filename, sample_feature_input):
        """Class predictions must strictly contain values in {0, 1}."""
        pipeline = joblib.load(MODELS_DIR / filename)
        preds = pipeline.predict(sample_feature_input)
        unique_classes = set(preds)
        assert unique_classes.issubset({0, 1}), f"Non-binary predictions found in {filename}: {unique_classes}"

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_probabilities_are_bounded_and_sum_to_one(self, filename, sample_feature_input):
        """Probabilities must be finite, within [0.0, 1.0], and row-sum to 1.0."""
        pipeline = joblib.load(MODELS_DIR / filename)
        probs = pipeline.predict_proba(sample_feature_input)

        assert np.all(np.isfinite(probs)), f"Non-finite probabilities in {filename}"
        assert np.all(probs >= 0.0), f"Negative probabilities in {filename}"
        assert np.all(probs <= 1.0), f"Probabilities exceeding 1.0 in {filename}"
        assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-5), f"Probabilities do not sum to 1 in {filename}"


# =====================================================================
# 3. MISSING VALUE & SCHEMA ROBUSTNESS TESTS
# =====================================================================

class TestModelRobustness:
    """Tests ensuring pipelines gracefully handle missing values and invalid schemas."""

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_pipeline_handles_missing_measurements(self, filename, sample_feature_input):
        """Pipelines must process inputs containing NaNs via median imputation without error."""
        df_with_nan = sample_feature_input.copy()
        df_with_nan.loc[0, "height"] = np.nan
        df_with_nan.loc[0, "bmi"] = np.nan
        df_with_nan.loc[1, "ap_hi"] = np.nan
        df_with_nan.loc[1, "pulse_pressure"] = np.nan
        df_with_nan.loc[1, "map"] = np.nan
        df_with_nan.loc[2, "weight"] = np.nan

        pipeline = joblib.load(MODELS_DIR / filename)
        preds = pipeline.predict(df_with_nan)
        probs = pipeline.predict_proba(df_with_nan)

        assert preds.shape == (len(df_with_nan),)
        assert probs.shape == (len(df_with_nan), 2)
        assert not np.any(np.isnan(preds)), f"NaN in predictions for {filename}"
        assert not np.any(np.isnan(probs)), f"NaN in probabilities for {filename}"

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_pipeline_handles_missing_gender(self, filename, sample_feature_input):
        """Pipelines must process missing gender inputs via most-frequent imputation."""
        df_missing_gender = sample_feature_input.copy()
        df_missing_gender.loc[0, "gender"] = np.nan

        pipeline = joblib.load(MODELS_DIR / filename)
        preds = pipeline.predict(df_missing_gender)
        assert len(preds) == len(df_missing_gender)

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_missing_required_column_raises_error(self, filename, sample_feature_input):
        """Passing an input missing a required feature column must raise an error."""
        df_incomplete = sample_feature_input.drop(columns=["age"])
        pipeline = joblib.load(MODELS_DIR / filename)

        with pytest.raises(Exception):
            _ = pipeline.predict(df_incomplete)


# =====================================================================
# 4. REPRODUCIBILITY & SERIALIZATION EQUIVALENCE TESTS
# =====================================================================

class TestModelSerialization:
    """Tests verifying serialization stability and prediction reproducibility."""

    @pytest.mark.parametrize("filename", MODEL_FILENAMES)
    def test_serialization_reproducibility(self, filename, sample_feature_input):
        """
        Loading a model, making predictions, resaving to a temporary file,
        reloading, and re-predicting must produce identical results.
        """
        orig_model = joblib.load(MODELS_DIR / filename)
        orig_preds = orig_model.predict(sample_feature_input)
        orig_probs = orig_model.predict_proba(sample_feature_input)

        with tempfile.NamedTemporaryFile(suffix=".joblib", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            joblib.dump(orig_model, tmp_path)
            reloaded_model = joblib.load(tmp_path)

            reloaded_preds = reloaded_model.predict(sample_feature_input)
            reloaded_probs = reloaded_model.predict_proba(sample_feature_input)

            np.testing.assert_array_equal(
                orig_preds,
                reloaded_preds,
                err_msg=f"Class predictions differ after reserialization: {filename}",
            )
            np.testing.assert_allclose(
                orig_probs,
                reloaded_probs,
                atol=1e-7,
                err_msg=f"Probabilities differ after reserialization: {filename}",
            )
        finally:
            if tmp_path.exists():
                tmp_path.unlink()
