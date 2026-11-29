"""
Tests for Batch 3C: Subgroup Performance and Stability Analysis

Validates:
1. Subgroup assignment and boundary logic.
2. Age bin boundaries and edge cases.
3. Gender group mapping.
4. Metric computation accuracy and edge-case resilience (empty, single-class).
5. Determinism and validity of bootstrap confidence intervals.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Local imports
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from subgroup_analysis import (
    DEFAULT_AGE_BINS,
    DEFAULT_AGE_LABELS,
    assign_age_groups,
    bootstrap_gender_roc_auc_difference,
    bootstrap_subgroup_metrics,
    compute_classification_metrics,
)
from train import get_train_val_splits


@pytest.fixture(scope="module")
def validation_data():
    """Load validation partition strictly via get_train_val_splits."""
    _, X_val, _, y_val = get_train_val_splits()
    return X_val, y_val


class TestAgeBinningAndSubgroupAssignment:
    """Validate age bin boundaries and subgroup assignment rules."""

    def test_age_bin_boundaries_exact(self):
        """Verify boundary assignment: [0, 45), [45, 50), [50, 55), [55, 60), [60, 120)."""
        test_ages = pd.Series([29.5, 44.99, 45.0, 49.99, 50.0, 54.99, 55.0, 59.99, 60.0, 64.9, 70.0])
        binned = assign_age_groups(test_ages)

        expected = ["<45", "<45", "45-49", "45-49", "50-54", "50-54", "55-59", "55-59", "60+", "60+", "60+"]
        assert list(binned.astype(str)) == expected

    def test_age_binning_covers_all_validation_records(self, validation_data):
        """Ensure no validation records produce NaN in age binning."""
        X_val, _ = validation_data
        age_bins = assign_age_groups(X_val["age"])

        assert age_bins.isna().sum() == 0, "Age binning produced unmapped NaN values"
        assert set(age_bins.unique()) == set(DEFAULT_AGE_LABELS)
        assert len(age_bins) == len(X_val)

    def test_gender_group_mapping_and_counts(self, validation_data):
        """Verify gender values strictly conform to {1, 2} in validation partition."""
        X_val, _ = validation_data
        unique_genders = set(X_val["gender"].unique())

        assert unique_genders == {1, 2}, f"Unexpected gender values: {unique_genders}"
        counts = X_val["gender"].value_counts()
        assert counts[1] == 6782, f"Expected 6,782 records for gender 1, found {counts[1]}"
        assert counts[2] == 3718, f"Expected 3,718 records for gender 2, found {counts[2]}"


class TestMetricComputationAndEdgeCases:
    """Validate mathematical correctness and robustness of metric computation."""

    def test_perfect_prediction_case(self):
        """Verify perfect prediction metrics."""
        y_true = np.array([0, 0, 1, 1])
        y_prob = np.array([0.1, 0.2, 0.8, 0.9])
        m = compute_classification_metrics(y_true, y_prob, threshold=0.50)

        assert m["accuracy"] == 1.0
        assert m["balanced_accuracy"] == 1.0
        assert m["precision"] == 1.0
        assert m["recall"] == 1.0
        assert m["specificity"] == 1.0
        assert m["f1_score"] == 1.0
        assert m["roc_auc"] == 1.0
        assert m["tp"] == 2 and m["tn"] == 2 and m["fp"] == 0 and m["fn"] == 0

    def test_empty_input_handling(self):
        """Verify empty arrays return graceful dictionary without unhandled exceptions."""
        m = compute_classification_metrics(np.array([]), np.array([]))
        assert m["n_samples"] == 0
        assert np.isnan(m["accuracy"])

    def test_single_class_positive_only(self):
        """Verify behavior when subgroup contains only positive records."""
        y_true = np.array([1, 1, 1, 1])
        y_prob = np.array([0.7, 0.8, 0.9, 0.6])
        m = compute_classification_metrics(y_true, y_prob, threshold=0.50)

        assert m["n_samples"] == 4
        assert m["n_pos"] == 4 and m["n_neg"] == 0
        assert m["recall"] == 1.0
        assert m["roc_auc"] is None or np.isnan(m["roc_auc"])

    def test_single_class_negative_only(self):
        """Verify behavior when subgroup contains only negative records."""
        y_true = np.array([0, 0, 0, 0])
        y_prob = np.array([0.2, 0.3, 0.1, 0.4])
        m = compute_classification_metrics(y_true, y_prob, threshold=0.50)

        assert m["n_samples"] == 4
        assert m["n_pos"] == 0 and m["n_neg"] == 4
        assert m["specificity"] == 1.0
        assert m["roc_auc"] is None or np.isnan(m["roc_auc"])

    def test_small_subgroup_degradation(self):
        """Verify small subgroup (N = 5) computes without crashing."""
        y_true = np.array([0, 1, 0, 1, 0])
        y_prob = np.array([0.2, 0.8, 0.6, 0.9, 0.1])
        m = compute_classification_metrics(y_true, y_prob, threshold=0.50)

        assert m["n_samples"] == 5
        assert np.isfinite(m["accuracy"])
        assert np.isfinite(m["balanced_accuracy"])


class TestBootstrapConfidenceIntervals:
    """Validate statistical uncertainty computation via bootstrap resampling."""

    def test_bootstrap_determinism(self):
        """Verify identical bootstrap results when using identical random_state."""
        rng = np.random.RandomState(42)
        y_true = rng.randint(0, 2, size=200)
        y_prob = rng.uniform(0, 1, size=200)

        ci1 = bootstrap_subgroup_metrics(y_true, y_prob, random_state=42, n_bootstraps=100)
        ci2 = bootstrap_subgroup_metrics(y_true, y_prob, random_state=42, n_bootstraps=100)

        assert ci1 == ci2, "Bootstrap confidence intervals must be deterministic given identical seed"

    def test_bootstrap_confidence_interval_bounds(self):
        """Verify CI lower bound is less than or equal to upper bound and bounds are within [0, 1]."""
        rng = np.random.RandomState(42)
        y_true = rng.randint(0, 2, size=500)
        y_prob = rng.uniform(0.1, 0.9, size=500)

        cis = bootstrap_subgroup_metrics(y_true, y_prob, random_state=42, n_bootstraps=200)

        for m_name, (low, high) in cis.items():
            if low is not None and high is not None:
                assert 0.0 <= low <= high <= 1.0, f"Invalid CI bounds for {m_name}: [{low}, {high}]"

    def test_gender_roc_auc_difference_bootstrap(self):
        """Verify direct bootstrap calculation for Delta = ROC-AUC(Gender 2) - ROC-AUC(Gender 1)."""
        rng = np.random.RandomState(42)
        n1, n2 = 300, 200
        y_true_g1 = rng.binomial(1, 0.5, size=n1)
        y_prob_g1 = np.clip(y_true_g1 * 0.4 + rng.uniform(0.1, 0.5, size=n1), 0, 1)

        y_true_g2 = rng.binomial(1, 0.5, size=n2)
        y_prob_g2 = np.clip(y_true_g2 * 0.4 + rng.uniform(0.1, 0.5, size=n2), 0, 1)

        res = bootstrap_gender_roc_auc_difference(
            y_true_g1=y_true_g1,
            y_prob_g1=y_prob_g1,
            y_true_g2=y_true_g2,
            y_prob_g2=y_prob_g2,
            n_bootstraps=100,
            random_state=42,
        )

        assert "observed_auc_gender_1" in res
        assert "observed_auc_gender_2" in res
        assert "observed_difference" in res
        assert "ci_lower" in res
        assert "ci_upper" in res
        assert res["n_valid_bootstraps"] == 100
        assert res["ci_lower"] <= res["observed_difference"] <= res["ci_upper"]
        assert -1.0 <= res["ci_lower"] <= res["ci_upper"] <= 1.0

    def test_gender_roc_auc_difference_determinism(self):
        """Verify direct bootstrap calculation is deterministic given identical random seed."""
        rng = np.random.RandomState(42)
        y_t1 = rng.binomial(1, 0.5, size=150)
        y_p1 = rng.uniform(0, 1, size=150)
        y_t2 = rng.binomial(1, 0.5, size=150)
        y_p2 = rng.uniform(0, 1, size=150)

        res1 = bootstrap_gender_roc_auc_difference(y_t1, y_p1, y_t2, y_p2, n_bootstraps=50, random_state=42)
        res2 = bootstrap_gender_roc_auc_difference(y_t1, y_p1, y_t2, y_p2, n_bootstraps=50, random_state=42)

        assert res1 == res2, "Direct bootstrap must produce identical results with same random_state"

    def test_gender_roc_auc_difference_degenerate(self):
        """Verify degenerate single-class subgroup returns None CI gracefully."""
        y_t1 = np.ones(100, dtype=int)
        y_p1 = np.random.uniform(0, 1, size=100)
        y_t2 = np.array([0, 1] * 50)
        y_p2 = np.random.uniform(0, 1, size=100)

        res = bootstrap_gender_roc_auc_difference(y_t1, y_p1, y_t2, y_p2, n_bootstraps=50, random_state=42)
        assert res["observed_difference"] is None
        assert res["ci_lower"] is None
        assert res["ci_upper"] is None
        assert res["n_valid_bootstraps"] == 0
