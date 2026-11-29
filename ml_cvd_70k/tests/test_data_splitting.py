"""
HeartGuard AI - Data Partitioning & Leakage Verification Tests (Phase D)

Validates partition sizes, mutual exclusivity, full coverage, stratification balance,
deterministic loading, and guarantees of test partition isolation.
"""

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

# Ensure src is importable
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from feature_engineering import DATA_PATH, create_features
from train import PROCESSED_DATA_DIR, get_data_splits


@pytest.fixture(scope="module")
def raw_dataset() -> pd.DataFrame:
    """Fixture to load raw CSV once for partition checks."""
    assert DATA_PATH.exists()
    return pd.read_csv(DATA_PATH, sep=";")


@pytest.fixture(scope="module")
def saved_split_indices() -> dict:
    """Fixture to load persisted split indices."""
    indices_path = PROCESSED_DATA_DIR / "split_indices.joblib"
    assert indices_path.exists(), f"split_indices.joblib missing at: {indices_path}"
    return joblib.load(indices_path)


# =====================================================================
# 1. SPLIT PARTITION SIZE & INTEGRITY TESTS
# =====================================================================

class TestDataSplitsIntegrity:
    """Tests confirming partition shapes, uniqueness, and non-overlapping bounds."""

    def test_partition_sizes(self, saved_split_indices):
        """Train=49,000 (70%), Val=10,500 (15%), Test=10,500 (15%)."""
        train_idx = saved_split_indices["train_indices"]
        val_idx = saved_split_indices["val_indices"]
        test_idx = saved_split_indices["test_indices"]

        assert len(train_idx) == 49000, f"Expected 49,000 train samples, got {len(train_idx)}"
        assert len(val_idx) == 10500, f"Expected 10,500 val samples, got {len(val_idx)}"
        assert len(test_idx) == 10500, f"Expected 10,500 test samples, got {len(test_idx)}"
        assert len(train_idx) + len(val_idx) + len(test_idx) == 70000

    def test_no_duplicate_indices_within_any_split(self, saved_split_indices):
        """No duplicate record index may exist within any partition."""
        train_idx = saved_split_indices["train_indices"]
        val_idx = saved_split_indices["val_indices"]
        test_idx = saved_split_indices["test_indices"]

        assert len(train_idx) == len(set(train_idx)), "Duplicates found in train_indices"
        assert len(val_idx) == len(set(val_idx)), "Duplicates found in val_indices"
        assert len(test_idx) == len(set(test_idx)), "Duplicates found in test_indices"

    def test_splits_are_mutually_exclusive(self, saved_split_indices):
        """Pairwise intersection between all three partitions must be strictly empty."""
        train_set = set(saved_split_indices["train_indices"])
        val_set = set(saved_split_indices["val_indices"])
        test_set = set(saved_split_indices["test_indices"])

        train_val_overlap = train_set.intersection(val_set)
        train_test_overlap = train_set.intersection(test_set)
        val_test_overlap = val_set.intersection(test_set)

        assert len(train_val_overlap) == 0, f"Train and Val overlap: {len(train_val_overlap)} records"
        assert len(train_test_overlap) == 0, f"Train and Test overlap: {len(train_test_overlap)} records"
        assert len(val_test_overlap) == 0, f"Val and Test overlap: {len(val_test_overlap)} records"

    def test_splits_union_covers_all_70k_records(self, saved_split_indices, raw_dataset):
        """The union of the three splits must exactly equal the entire raw index set."""
        all_indices = set(range(len(raw_dataset)))
        split_union = (
            set(saved_split_indices["train_indices"])
            | set(saved_split_indices["val_indices"])
            | set(saved_split_indices["test_indices"])
        )
        assert split_union == all_indices
        assert len(split_union) == 70000


# =====================================================================
# 2. STRATIFICATION BALANCE & DETERMINISM TESTS
# =====================================================================

class TestStratificationAndDeterminism:
    """Tests confirming stratified target balance and deterministic loading."""

    def test_stratification_target_proportions(self, saved_split_indices, raw_dataset):
        """Target distribution (cardio=0 vs 1) must remain consistent across partitions."""
        y = raw_dataset["cardio"]
        total_pos_ratio = y.mean()  # ~0.4997

        y_train = y.iloc[saved_split_indices["train_indices"]]
        y_val = y.iloc[saved_split_indices["val_indices"]]
        y_test = y.iloc[saved_split_indices["test_indices"]]

        train_pos_ratio = y_train.mean()
        val_pos_ratio = y_val.mean()
        test_pos_ratio = y_test.mean()

        # Check positive ratio is identical to total within 0.001
        assert np.isclose(train_pos_ratio, total_pos_ratio, atol=1e-3)
        assert np.isclose(val_pos_ratio, total_pos_ratio, atol=1e-3)
        assert np.isclose(test_pos_ratio, total_pos_ratio, atol=1e-3)

        # Confirm exact counts
        assert (y_train == 0).sum() == 24515
        assert (y_train == 1).sum() == 24485
        assert (y_val == 0).sum() == 5253
        assert (y_val == 1).sum() == 5247
        assert (y_test == 0).sum() == 5253
        assert (y_test == 1).sum() == 5247

    def test_get_data_splits_is_deterministic(self):
        """Calling get_data_splits multiple times must yield identical DataFrames."""
        X_tr1, X_val1, X_te1, y_tr1, y_val1, y_te1 = get_data_splits(save_indices=False)
        X_tr2, X_val2, X_te2, y_tr2, y_val2, y_te2 = get_data_splits(save_indices=False)

        pd.testing.assert_frame_equal(X_tr1, X_tr2)
        pd.testing.assert_frame_equal(X_val1, X_val2)
        pd.testing.assert_frame_equal(X_te1, X_te2)
        pd.testing.assert_series_equal(y_tr1, y_tr2)
        pd.testing.assert_series_equal(y_val1, y_val2)
        pd.testing.assert_series_equal(y_te1, y_te2)

    def test_get_data_splits_matches_persisted_indices(self, saved_split_indices):
        """get_data_splits must exactly match the row indices stored in split_indices.joblib."""
        X_train, X_val, X_test, _, _, _ = get_data_splits(save_indices=False)
        assert list(X_train.index) == saved_split_indices["train_indices"]
        assert list(X_val.index) == saved_split_indices["val_indices"]
        assert list(X_test.index) == saved_split_indices["test_indices"]
