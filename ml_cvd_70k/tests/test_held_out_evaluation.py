"""
Unit & Integration Tests for Batch 3D: Held-Out Test Evaluation Architecture

CRITICAL DATA ISOLATION GUARD:
All tests in this suite operate EXCLUSIVELY on synthetic mock data and temporary
filesystem fixtures (tmp_path). The real held-out test partition is NEVER loaded,
materialized, or accessed by any test in this file.

Test Coverage:
1. ExecutionLockManager persistent state transitions, concurrency locks, and immutability.
2. ArtifactStagingManager transaction safety, manifest generation, and commit atomicity.
3. Row-selective test loader logic using synthetic CSV fixtures (index alignment, header skipping).
4. Dual calibration regression mathematics and probability clipping boundaries.
5. Bounded bootstrap engine with transparent replicate accounting and fail-closed policies.
6. Independent joint difference bootstrap mathematics and determinism.
7. Classification-Derived Indicators mathematical exactness.
"""

import fcntl
import json
import os
import sys
from pathlib import Path
from typing import Dict

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import accuracy_score, roc_auc_score

# Ensure local imports
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from test_evaluation import (
    ExecutionLockManager,
    ArtifactStagingManager,
    verify_committed_artifacts,
    verify_artifact_set_validity,
    get_test_split,
    evaluate_calibration_metrics,
    bounded_bootstrap_metric,
    compute_independent_joint_difference_bootstrap,
    compute_classification_derived_indicators,
    run_test_evaluation_pipeline,
    _safe_stderr_write,
    generate_test_report_markdown,
    AUTHORITATIVE_VAL_BENCHMARK,
)


@pytest.fixture
def synthetic_csv_and_splits(tmp_path: Path):
    """
    Generate an isolated, synthetic 60-row dataset and corresponding split indices.
    Split: 40 train, 10 val, 10 test.
    """
    csv_path = tmp_path / "mock_cardio.csv"
    indices_path = tmp_path / "mock_split_indices.joblib"

    # Create 60 synthetic records with realistic columns
    rng = np.random.RandomState(42)
    n = 60
    df = pd.DataFrame({
        "id": np.arange(100, 100 + n),
        "age": rng.randint(14000, 23000, n),
        "gender": rng.choice([1, 2], n),
        "height": rng.randint(155, 185, n),
        "weight": rng.uniform(55.0, 95.0, n),
        "ap_hi": rng.randint(100, 170, n),
        "ap_lo": rng.randint(70, 100, n),
        "cholesterol": rng.choice([1, 2, 3], n),
        "gluc": rng.choice([1, 2, 3], n),
        "smoke": rng.choice([0, 1], n),
        "alco": rng.choice([0, 1], n),
        "active": rng.choice([0, 1], n),
        "cardio": rng.choice([0, 1], n),
    })
    df.to_csv(csv_path, sep=";", index=False)

    all_indices = list(range(n))
    train_idx = all_indices[:40]
    val_idx = all_indices[40:50]
    test_idx = all_indices[50:60]

    joblib.dump({
        "train_indices": train_idx,
        "val_indices": val_idx,
        "test_indices": test_idx,
        "random_state": 42,
    }, indices_path)

    return csv_path, indices_path, test_idx


class TestExecutionLockManager:
    """Verify persistent state transitions and concurrency guards."""

    def test_unstarted_requires_confirmation_flag(self, tmp_path: Path):
        """Acquiring lock without confirmation flag must raise PermissionError."""
        lock_mgr = ExecutionLockManager(tmp_path)
        with pytest.raises(PermissionError, match="UNBLINDING BLOCKED"):
            lock_mgr.acquire_execution_authorization(confirm_unblinding=False)

    def test_successful_authorization_transitions_to_in_progress(self, tmp_path: Path):
        """Authorizing execution sets state to in_progress with execution metadata."""
        lock_mgr = ExecutionLockManager(tmp_path)
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        assert isinstance(exec_id, str) and len(exec_id) > 10
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "in_progress"
        assert ledger["execution_id"] == exec_id
        assert ledger["execution_pid"] == os.getpid()
        assert ledger["started_at"] is not None
        assert ledger["completed_at"] is None

    def test_completed_state_is_permanent_and_unrecoverable(self, tmp_path: Path):
        """A completed run must NEVER allow re-evaluation, even with recovery flag."""
        lock_mgr = ExecutionLockManager(tmp_path)
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr.mark_completed({"test_artifact.json": {"size_bytes": 100, "sha256": "dummy"}})

        # Verify completed state in ledger
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "completed"

        # Attempting to re-authorize must raise PermissionError
        with pytest.raises(PermissionError, match="TERMINAL STATE.*ALREADY COMPLETED"):
            lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        # Attempting with recovery flag must ALSO raise PermissionError
        with pytest.raises(PermissionError, match="TERMINAL STATE.*ALREADY COMPLETED"):
            lock_mgr.acquire_execution_authorization(confirm_unblinding=True, recover_interrupted=True)

    def test_interrupted_run_blocks_silent_retry(self, tmp_path: Path):
        """An active/interrupted run must block automatic re-execution."""
        lock_mgr1 = ExecutionLockManager(tmp_path)
        _ = lock_mgr1.acquire_execution_authorization(confirm_unblinding=True)
        # Simulate unhandled process exit (release flock but leave in_progress in ledger)
        lock_mgr1._release_flock()

        lock_mgr2 = ExecutionLockManager(tmp_path)
        with pytest.raises(RuntimeError, match="INTERRUPTED.*EXECUTION DETECTED"):
            lock_mgr2.acquire_execution_authorization(confirm_unblinding=True, recover_interrupted=False)

    def test_interrupted_run_can_be_recovered_with_explicit_flag(self, tmp_path: Path):
        """Passing recover_interrupted=True allows authorized recovery and logs event."""
        lock_mgr1 = ExecutionLockManager(tmp_path)
        _ = lock_mgr1.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr1._release_flock()

        lock_mgr2 = ExecutionLockManager(tmp_path)
        new_exec_id = lock_mgr2.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Manual operator authorized restart after crash",
        )

        assert new_exec_id is not None
        ledger = lock_mgr2.read_ledger()
        assert ledger["status"] == "in_progress"
        assert len(ledger.get("audit_log", [])) >= 1
        assert ledger["audit_log"][-1]["event"] == "operator_recovery_authorized"

    def test_recovery_flag_without_confirmation_flag_is_blocked(self, tmp_path: Path):
        """Recovery flag cannot independently authorize execution without confirmation flag."""
        lock_mgr1 = ExecutionLockManager(tmp_path)
        _ = lock_mgr1.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr1._release_flock()

        lock_mgr2 = ExecutionLockManager(tmp_path)
        with pytest.raises(PermissionError, match="UNBLINDING BLOCKED"):
            lock_mgr2.acquire_execution_authorization(confirm_unblinding=False, recover_interrupted=True)

    def test_recovery_flag_cannot_recover_completed_state(self, tmp_path: Path):
        """Passing recover_interrupted=True on a completed ledger must be permanently rejected."""
        lock_mgr = ExecutionLockManager(tmp_path)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr.mark_completed({"mock_artifact.json": {"size_bytes": 10, "sha256": "abc"}})

        lock_mgr2 = ExecutionLockManager(tmp_path)
        with pytest.raises(PermissionError, match="TERMINAL STATE"):
            lock_mgr2.acquire_execution_authorization(confirm_unblinding=True, recover_interrupted=True)

    def test_mark_failed_records_failure_state(self, tmp_path: Path):
        """mark_failed records failed status and error message."""
        lock_mgr = ExecutionLockManager(tmp_path)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr.mark_failed("Simulated pipeline exception")

        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "failed"
        assert "Simulated pipeline exception" in ledger["error_message"]

    def test_normal_acquisition_and_verification(self, tmp_path: Path):
        """Normal authorization acquisition succeeds and verifies active ownership."""
        lock_mgr = ExecutionLockManager(tmp_path)
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        assert exec_id is not None
        assert lock_mgr.verify_active_lock_ownership() is True
        lock_mgr.release()

    def test_release_through_manager_invalidates_ownership(self, tmp_path: Path):
        """Releasing lock through the manager invalidates ownership state and closes descriptor."""
        lock_mgr = ExecutionLockManager(tmp_path)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        assert lock_mgr.verify_active_lock_ownership() is True

        lock_mgr.release()
        assert lock_mgr.verify_active_lock_ownership() is False
        assert lock_mgr._is_owner is False
        assert lock_mgr._fd is None

    def test_cleanup_invalidates_ownership(self, tmp_path: Path):
        """Calling cleanup on manager invalidates ownership state and releases resources."""
        lock_mgr = ExecutionLockManager(tmp_path)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        assert lock_mgr.verify_active_lock_ownership() is True

        lock_mgr.cleanup()
        assert lock_mgr.verify_active_lock_ownership() is False
        assert lock_mgr._is_owner is False
        assert lock_mgr._fd is None

    def test_second_manager_cannot_acquire_while_first_holds_lock(self, tmp_path: Path):
        """A second manager cannot acquire execution authorization while the first holds the lock."""
        m1 = ExecutionLockManager(tmp_path)
        _ = m1.acquire_execution_authorization(confirm_unblinding=True)

        m2 = ExecutionLockManager(tmp_path)
        with pytest.raises(BlockingIOError, match="CONCURRENT EXECUTION BLOCKED"):
            m2.acquire_execution_authorization(confirm_unblinding=True)

        assert m2.verify_active_lock_ownership() is False
        assert m1.verify_active_lock_ownership() is True
        m1.release()

    def test_verification_fails_after_manager_controlled_release(self, tmp_path: Path):
        """After manager-controlled release, verify_active_lock_ownership returns False."""
        lock_mgr = ExecutionLockManager(tmp_path)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr.release()
        assert lock_mgr.verify_active_lock_ownership() is False

    def test_exceptions_during_execution_release_resources_and_leave_ledger_recoverable(self, tmp_path: Path):
        """Exceptions during execution release lock resources and leave ledger in recoverable (not completed) state."""
        lock_mgr = ExecutionLockManager(tmp_path)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        # Simulate execution exception triggering mark_failed
        lock_mgr.mark_failed("Simulated computational failure")

        # Resources must be released
        assert lock_mgr.verify_active_lock_ownership() is False
        assert lock_mgr._fd is None

        # Ledger must be 'failed', NEVER 'completed'
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "failed"

        # Silent re-execution without recovery flag must be blocked
        m2 = ExecutionLockManager(tmp_path)
        with pytest.raises(RuntimeError, match="INTERRUPTED/FAILED EXECUTION DETECTED"):
            m2.acquire_execution_authorization(confirm_unblinding=True, recover_interrupted=False)

        # Execution WITH recovery flag must succeed (it is recoverable)
        new_exec_id = m2.acquire_execution_authorization(confirm_unblinding=True, recover_interrupted=True)
        assert new_exec_id is not None
        assert m2.verify_active_lock_ownership() is True
        m2.release()


class TestArtifactStagingManager:
    """Verify transaction-safe multi-file staging and atomic commit."""

    def test_staging_abort_leaves_no_files_in_base_dir(self, tmp_path: Path):
        """Aborting staging cleans up staging directory and touches nothing in base dir."""
        base_dir = tmp_path / "reports"
        base_dir.mkdir()
        staging_mgr = ArtifactStagingManager("exec-123", base_dir)

        p = staging_mgr.get_staged_path("BATCH3D_TEST_METRICS.json")
        p.write_text('{"status": "partial"}')

        assert p.exists()
        assert not (base_dir / "BATCH3D_TEST_METRICS.json").exists()

        staging_mgr.abort()
        assert not staging_mgr.staging_dir.exists()
        assert not (base_dir / "BATCH3D_TEST_METRICS.json").exists()

    def test_staging_commit_copies_all_files_and_cleans_staging(self, tmp_path: Path):
        """commit_artifacts verifies manifest, copies files, and removes staging dir."""
        base_dir = tmp_path / "reports"
        base_dir.mkdir()
        staging_mgr = ArtifactStagingManager("exec-456", base_dir)

        f1 = staging_mgr.get_staged_path("file1.json")
        f1.write_text('{"hello": "world"}')
        f2 = staging_mgr.get_staged_path("file2.txt")
        f2.write_text("sample content")

        manifest = staging_mgr.commit_artifacts()

        assert "file1.json" in manifest
        assert "file2.txt" in manifest
        assert (base_dir / "file1.json").read_text() == '{"hello": "world"}'
        assert (base_dir / "file2.txt").read_text() == "sample content"
        assert not staging_mgr.staging_dir.exists()

    def test_artifact_set_validity_requires_completed_ledger_and_matching_manifest(self, tmp_path: Path):
        """Artifact set is valid ONLY IF ledger status is completed and all manifest files match."""
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()

        # Case 1: Uncompleted / missing ledger -> False
        valid, msg = verify_artifact_set_validity(reports_dir)
        assert not valid
        assert "expected 'completed'" in msg

        # Stage and commit artifacts
        staging_mgr = ArtifactStagingManager("exec-789", reports_dir)
        f1 = staging_mgr.get_staged_path("BATCH3D_TEST_METRICS.json")
        f1.write_text('{"eval": "complete"}')
        manifest = staging_mgr.commit_artifacts()

        # Case 2: Files exist in reports/, but ledger is still in_progress -> False
        lock_mgr = ExecutionLockManager(reports_dir)
        _ = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        valid, msg = verify_artifact_set_validity(reports_dir)
        assert not valid
        assert "expected 'completed'" in msg

        # Case 3: Mark completed with manifest -> True
        lock_mgr.mark_completed(manifest)
        valid, msg = verify_artifact_set_validity(reports_dir)
        assert valid
        assert "verified" in msg

        # Case 4: File tampered -> False
        (reports_dir / "BATCH3D_TEST_METRICS.json").write_text('{"tampered": true}')
        valid, msg = verify_artifact_set_validity(reports_dir)
        assert not valid
        assert "SHA-256 mismatch" in msg or "size mismatch" in msg

        # Case 5: File missing -> False
        (reports_dir / "BATCH3D_TEST_METRICS.json").unlink()
        valid, msg = verify_artifact_set_validity(reports_dir)
        assert not valid
        assert "is missing from" in msg

    def test_pipeline_completion_is_final_success_transition(self, tmp_path: Path):
        """Committed artifacts and baseline integrity must be verified BEFORE ledger is marked completed."""
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()

        # Create staged artifacts
        staging_mgr = ArtifactStagingManager("exec-order-test", reports_dir)
        f1 = staging_mgr.get_staged_path("BATCH3D_TEST_METRICS.json")
        f1.write_text('{"status": "staged"}')
        manifest = staging_mgr.commit_artifacts()

        # Step 1: Pre-transition verification of committed files against manifest
        valid, msg = verify_committed_artifacts(reports_dir, manifest)
        assert valid is True

        # Step 2: Corrupted file prevents completion transition
        (reports_dir / "BATCH3D_TEST_METRICS.json").write_text('{"status": "corrupted"}')
        valid, msg = verify_committed_artifacts(reports_dir, manifest)
        assert valid is False

        # Ledger remains uncompleted
        lock_mgr = ExecutionLockManager(reports_dir)
        ledger = lock_mgr.read_ledger()
        assert ledger.get("status") != "completed"


class TestSyntheticRowSelectiveTestLoader:
    """Verify row-selective ingestion logic and strict multi-gate authorization checks on isolated synthetic fixtures."""

    def test_get_test_split_reads_only_test_rows(self, tmp_path: Path, synthetic_csv_and_splits):
        """Verify get_test_split loads designated mock test rows when all 4 authorization gates pass."""
        csv_path, indices_path, test_idx = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        X_test, y_test = get_test_split(
            data_path=csv_path,
            indices_path=indices_path,
            confirm_unblinding=True,
            lock_manager=lock_mgr,
            execution_id=exec_id,
        )

        assert len(X_test) == len(test_idx) == 10
        assert len(y_test) == len(test_idx) == 10
        # Row index alignment check
        assert list(X_test.index) == test_idx
        assert list(y_test.index) == test_idx
        # Feature columns check
        assert "bmi" in X_test.columns
        assert "pulse_pressure" in X_test.columns
        assert "map" in X_test.columns

    def test_direct_call_without_lock_manager_is_blocked(self, synthetic_csv_and_splits):
        """Direct call to get_test_split without ExecutionLockManager must raise PermissionError."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        with pytest.raises(PermissionError, match="Direct access to get_test_split\\(\\) without an active ExecutionLockManager is strictly prohibited"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=None,
            )

    def test_confirmation_flag_alone_cannot_bypass_ledger(self, monkeypatch, synthetic_csv_and_splits):
        """Confirmation flag (arg or env) cannot independently authorize data access without execution manager."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        # Case 1: confirm_unblinding=True alone
        with pytest.raises(PermissionError, match="The execution manager cannot be bypassed"):
            get_test_split(data_path=csv_path, indices_path=indices_path, confirm_unblinding=True, lock_manager=None)

        # Case 2: CONFIRM_HELD_OUT_TEST_EVALUATION=1 alone
        monkeypatch.setenv("CONFIRM_HELD_OUT_TEST_EVALUATION", "1")
        with pytest.raises(PermissionError, match="The execution manager cannot be bypassed"):
            get_test_split(data_path=csv_path, indices_path=indices_path, confirm_unblinding=False, lock_manager=None)

    def test_loader_rejects_unstarted_ledger(self, tmp_path: Path, synthetic_csv_and_splits):
        """Loader rejects access if ledger status is unstarted."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")
        # Do not call acquire_execution_authorization
        with pytest.raises(PermissionError, match="Persistent ledger status is 'unstarted', expected strictly 'in_progress'"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=lock_mgr,
            )

    def test_loader_rejects_failed_and_recovered_states(self, tmp_path: Path, synthetic_csv_and_splits):
        """Loader rejects access for failed and recovered states."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")

        # Test 'failed' state
        lock_mgr._write_ledger({"status": "failed", "execution_id": "exec-fail-123"})
        with pytest.raises(PermissionError, match="Persistent ledger status is 'failed', expected strictly 'in_progress'"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=lock_mgr,
            )

        # Test 'recovered' state
        lock_mgr._write_ledger({"status": "recovered", "execution_id": "exec-rec-123"})
        with pytest.raises(PermissionError, match="Persistent ledger status is 'recovered', expected strictly 'in_progress'"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=lock_mgr,
            )

    def test_completed_ledger_cannot_be_bypassed_through_direct_loader_invocation(self, tmp_path: Path, synthetic_csv_and_splits):
        """A completed ledger permanently locks get_test_split against direct loader invocation."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)
        lock_mgr.mark_completed({"mock.json": {"size_bytes": 1, "sha256": "abc"}})

        with pytest.raises(PermissionError, match="Persistent ledger status is 'completed', expected strictly 'in_progress'"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=lock_mgr,
                execution_id=exec_id,
            )

    def test_mismatched_execution_id_rejected(self, tmp_path: Path, synthetic_csv_and_splits):
        """Loader raises PermissionError if the caller's execution_id does not match the active ledger."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        with pytest.raises(PermissionError, match="Execution ID mismatch"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=lock_mgr,
                execution_id="forged-uuid-9999",
            )

    def test_lock_ownership_required(self, tmp_path: Path, synthetic_csv_and_splits):
        """Loader raises PermissionError if the process does not hold the active exclusive file lock."""
        csv_path, indices_path, _ = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        # Invalidate lock ownership through manager release
        lock_mgr.release()

        with pytest.raises(PermissionError, match="The current process does not own the active exclusive file lock"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=True,
                lock_manager=lock_mgr,
                execution_id=exec_id,
            )

    def test_loader_rejects_without_confirmation_authorization(self, tmp_path: Path, monkeypatch, synthetic_csv_and_splits):
        """Even with in_progress status and flock, lack of explicit confirmation flag blocks loader."""
        monkeypatch.delenv("CONFIRM_HELD_OUT_TEST_EVALUATION", raising=False)
        csv_path, indices_path, _ = synthetic_csv_and_splits
        lock_mgr = ExecutionLockManager(tmp_path / "lock")
        exec_id = lock_mgr.acquire_execution_authorization(confirm_unblinding=True)

        with pytest.raises(PermissionError, match="Explicit confirmation authorization is mandatory"):
            get_test_split(
                data_path=csv_path,
                indices_path=indices_path,
                confirm_unblinding=False,
                lock_manager=lock_mgr,
                execution_id=exec_id,
            )


class TestCalibrationRegressionMathematics:
    """Verify dual calibration formulation and clipping boundaries."""

    def test_joint_calibration_and_citl_on_synthetic_data(self):
        """Verify joint calibration and CITL estimation on calibrated synthetic data."""
        rng = np.random.RandomState(42)
        n = 1000
        # Generate well-calibrated synthetic probabilities
        z_true = rng.randn(n)
        p_true = 1.0 / (1.0 + np.exp(-z_true))
        y_true = (rng.rand(n) < p_true).astype(int)

        calib = evaluate_calibration_metrics(y_true, p_true, n_bins=10)

        # Ideal slope ~ 1.0, ideal intercept ~ 0.0
        assert np.isclose(calib["calibration_slope"], 1.0, atol=0.25)
        assert np.isclose(calib["calibration_intercept_joint"], 0.0, atol=0.25)
        assert np.isclose(calib["calibration_in_the_large"], 0.0, atol=0.25)
        assert 0.0 <= calib["ece_quantile_10"] <= 0.10

    def test_boundary_probabilities_safe_clipping(self):
        """Verify probabilities at 0.0 and 1.0 do not cause -inf or inf in logit."""
        p_extreme = np.array([0.0, 1.0, 0.5, 0.0, 1.0])
        y_extreme = np.array([0, 1, 1, 0, 1])

        calib = evaluate_calibration_metrics(y_extreme, p_extreme, n_bins=2)
        assert np.isfinite(calib["calibration_slope"])
        assert np.isfinite(calib["calibration_intercept_joint"])
        assert np.isfinite(calib["calibration_in_the_large"])


class TestBoundedBootstrapEngine:
    """Verify bootstrap accounting, retry caps, and fail-closed policies."""

    def test_bootstrap_accounting_captures_replicates(self):
        """Verify accounting ledger records total attempts, valid count, and discards."""
        y = np.array([0, 1] * 50)
        p = np.linspace(0.1, 0.9, 100)
        pred = (p >= 0.5).astype(int)

        ci_low, ci_high, acc = bounded_bootstrap_metric(
            lambda y_b, p_b, pr_b: accuracy_score(y_b, pr_b),
            y, p, pred,
            metric_name="accuracy",
            B_target=100,
            B_max=120,
            random_state=42,
            fail_closed=True,
        )

        assert ci_low is not None and ci_high is not None
        assert ci_low <= ci_high
        assert acc["valid_replicates_collected"] == 100
        assert acc["total_attempts_executed"] >= 100
        assert acc["status"] == "available"

    def test_fail_closed_policy_on_impossible_replicates(self):
        """When valid replicates cannot be met within B_max, fail-closed raises error."""
        y = np.array([1, 1, 1, 1])  # Only 1 class -> impossible to compute valid ROC-AUC
        p = np.array([0.8, 0.9, 0.7, 0.85])
        pred = np.array([1, 1, 1, 1])

        with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
            bounded_bootstrap_metric(
                lambda y_b, p_b, pr_b: roc_auc_score(y_b, p_b),
                y, p, pred,
                metric_name="roc_auc",
                B_target=50,
                B_max=60,
                fail_closed=True,
            )

    def test_subgroup_unavailable_policy_returns_none(self):
        """When fail_closed=False, unavailable bootstrap returns None with reason."""
        y = np.array([1, 1, 1, 1])
        p = np.array([0.8, 0.9, 0.7, 0.85])
        pred = np.array([1, 1, 1, 1])

        ci_low, ci_high, acc = bounded_bootstrap_metric(
            lambda y_b, p_b, pr_b: roc_auc_score(y_b, p_b),
            y, p, pred,
            metric_name="small_slice_roc_auc",
            B_target=50,
            B_max=60,
            fail_closed=False,
        )

        assert ci_low is None
        assert ci_high is None
        assert acc["status"] == "unavailable"
        assert "below target" in acc["reason"]


class TestIndependentJointDifferenceBootstrap:
    """Verify independent joint bootstrap logic and determinism."""

    def test_joint_difference_bootstrap_calculation(self):
        """Compute difference bootstrap between synthetic validation and test arrays."""
        rng = np.random.RandomState(42)
        n = 100
        y_val = rng.choice([0, 1], n)
        p_val = rng.uniform(0.1, 0.9, n)
        pred_val = (p_val >= 0.5).astype(int)

        y_test = rng.choice([0, 1], n)
        p_test = rng.uniform(0.1, 0.9, n)
        pred_test = (p_test >= 0.5).astype(int)

        ci_low, ci_high, acc = compute_independent_joint_difference_bootstrap(
            lambda y_b, p_b, pr_b: accuracy_score(y_b, pr_b),
            y_val, p_val, pred_val,
            y_test, p_test, pred_test,
            metric_name="accuracy",
            B_target=100,
            B_max=120,
            random_state=42,
        )

        assert ci_low is not None and ci_high is not None
        assert ci_low <= ci_high
        assert acc["valid_replicates_collected"] == 100
        assert "spans_zero" in acc


class TestClassificationDerivedIndicators:
    """Verify diagnostic proportion calculations."""

    def test_derived_indicators_exact_mathematics(self):
        """Verify calculations for FPR, FNR, LR+, LR-, and COR."""
        tn, fp, fn, tp = 400, 100, 50, 450
        res = compute_classification_derived_indicators(tn, fp, fn, tp)

        assert np.isclose(res["false_positive_rate"], 100 / 500)  # 0.20
        assert np.isclose(res["false_negative_rate"], 50 / 500)   # 0.10
        assert np.isclose(res["true_positive_rate"], 450 / 500)   # 0.90
        assert np.isclose(res["true_negative_rate"], 400 / 500)   # 0.80

        expected_lr_plus = (450 / 500) / (100 / 500)  # 0.90 / 0.20 = 4.5
        expected_lr_minus = (50 / 500) / (400 / 500)  # 0.10 / 0.80 = 0.125
        expected_cor = (450 * 400) / (100 * 50)       # 180,000 / 5,000 = 36.0

        assert np.isclose(res["classification_positive_likelihood_ratio"], expected_lr_plus)
        assert np.isclose(res["classification_negative_likelihood_ratio"], expected_lr_minus)
        assert np.isclose(res["classification_odds_ratio"], expected_cor)


class TestPipelineExceptionSafety:
    """Verify nested try/finally exception safety, lock release, and durable recovery audit."""

    def test_normal_pipeline_failure_cleans_staging_and_records_failed_ledger(self, tmp_path: Path, monkeypatch):
        """Pipeline failure during execution marks ledger failed, aborts staging, and releases lock."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)

        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 1. Staging directory must be cleaned up
        assert not any(reports_dir.glob(".staging_*"))

        # 2. Ledger must record failed state and error message
        lock_mgr = ExecutionLockManager(reports_dir)
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "failed"
        assert "Simulated primary execution error" in ledger["error_message"]

        # 3. OS lock must be released: a new lock manager can acquire the lock
        new_lock_mgr = ExecutionLockManager(reports_dir)
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Recovery after simulated failure",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


    def test_staging_abort_raises_lock_released_and_primary_exception_preserved(
        self, tmp_path: Path, monkeypatch, capsys
    ):
        """When staging_mgr.abort() raises, primary exception is preserved, mark_failed executes, and lock is released."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_abort_raise(*args, **kwargs):
            raise OSError("Disk I/O error during staging abort")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(ArtifactStagingManager, "abort", mock_abort_raise)

        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 1. Secondary abort error reported to stderr without masking primary exception
        captured = capsys.readouterr()
        assert "[CLEANUP WARNING]" in captured.err
        assert "staging_mgr.abort() failed: Disk I/O error during staging abort" in captured.err

        # 2. mark_failed must still have executed despite abort raising
        lock_mgr = ExecutionLockManager(reports_dir)
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "failed"
        assert "Simulated primary execution error" in ledger["error_message"]

        # 3. OS lock must be released: new manager can acquire it
        new_lock_mgr = ExecutionLockManager(reports_dir)
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Post-abort-error recovery",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


    def test_mark_failed_raises_lock_released_and_primary_exception_preserved(
        self, tmp_path: Path, monkeypatch, capsys
    ):
        """When lock_mgr.mark_failed() raises, primary exception is preserved and lock cleanup executes."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_mark_failed_raise(self, error_message: str):
            raise RuntimeError("Ledger write permission denied in mark_failed")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(ExecutionLockManager, "mark_failed", mock_mark_failed_raise)

        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 1. Secondary mark_failed error reported to stderr
        captured = capsys.readouterr()
        assert "[CLEANUP WARNING]" in captured.err
        assert "lock_mgr.mark_failed() failed: Ledger write permission denied in mark_failed" in captured.err

        # 2. Staging abort executed
        assert not any(reports_dir.glob(".staging_*"))

        # 3. OS lock must be released despite mark_failed error
        new_lock_mgr = ExecutionLockManager(reports_dir)
        # Since mark_failed failed, the ledger was in_progress. With recover_interrupted=True, it can be recovered.
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Post-mark_failed-error recovery",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


    def test_both_cleanup_operations_raise_lock_released_and_primary_exception_preserved(
        self, tmp_path: Path, monkeypatch, capsys
    ):
        """When both abort() and mark_failed() raise, primary exception is preserved and lock cleanup still runs."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_abort_raise(*args, **kwargs):
            raise RuntimeError("Staging abort error")

        def mock_mark_failed_raise(self, error_message: str):
            raise RuntimeError("Mark failed error")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(ArtifactStagingManager, "abort", mock_abort_raise)
        monkeypatch.setattr(ExecutionLockManager, "mark_failed", mock_mark_failed_raise)

        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 1. Summary of both cleanup errors reported
        captured = capsys.readouterr()
        assert "[CLEANUP WARNING]" in captured.err
        assert "[CLEANUP SUMMARY] Encountered 2 secondary cleanup error(s):" in captured.err
        assert "staging_mgr.abort() failed: Staging abort error" in captured.err
        assert "lock_mgr.mark_failed() failed: Mark failed error" in captured.err

        # 2. OS lock must be released: new manager can acquire it
        new_lock_mgr = ExecutionLockManager(reports_dir)
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Post-dual-cleanup-error recovery",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


    def test_lock_cleanup_failure_does_not_mask_primary_exception(
        self, tmp_path: Path, monkeypatch, capsys
    ):
        """When lock_mgr.cleanup() raises an exception, the primary execution exception is still re-raised."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_cleanup_raise(self):
            # Invalidate ownership and release flock, then raise secondary exception
            self.release()
            raise RuntimeError("Unexpected socket/kernel fault during lock cleanup")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(ExecutionLockManager, "cleanup", mock_cleanup_raise)

        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        captured = capsys.readouterr()
        assert "[CLEANUP WARNING] Final lock cleanup encountered error: Unexpected socket/kernel fault during lock cleanup" in captured.err

    def test_recovery_event_durably_written_before_in_progress_transition(self, tmp_path: Path):
        """Recovery entry and status='recovered' must be durably written to disk before confirmation check."""
        lock_mgr = ExecutionLockManager(tmp_path)

        # Simulate prior failed run
        lock_mgr._write_ledger({
            "status": "failed",
            "execution_id": "failed-exec-uuid-555",
            "started_at": "2026-11-24 10:00:00 UTC",
            "failed_at": "2026-11-24 10:05:00 UTC",
            "error_message": "Prior out of memory error",
            "audit_log": [{"event": "initial_start", "timestamp": "2026-11-24 10:00:00 UTC"}]
        })

        # Calling acquire with recover_interrupted=True but confirm_unblinding=False
        # must durably update the ledger to 'recovered' and record the audit log BEFORE raising PermissionError
        with pytest.raises(PermissionError, match="UNBLINDING BLOCKED"):
            lock_mgr.acquire_execution_authorization(
                confirm_unblinding=False,
                recover_interrupted=True,
                audit_reason="Audited crash recovery by operator",
            )

        # Verify durable write to disk
        disk_ledger = lock_mgr.read_ledger()

        assert disk_ledger["status"] == "recovered"
        audit_log = disk_ledger.get("audit_log", [])
        assert len(audit_log) == 2
        recovery_entry = audit_log[-1]
        assert recovery_entry["event"] == "operator_recovery_authorized"
        assert recovery_entry["prior_execution_id"] == "failed-exec-uuid-555"
        assert recovery_entry["prior_status"] == "failed"
        assert recovery_entry["reason"] == "Audited crash recovery by operator"
        assert "timestamp" in recovery_entry

        # Verify lock was released upon PermissionError
        assert not lock_mgr._is_owner
        assert lock_mgr._fd is None

        # Confirm another manager can acquire lock when properly authorized
        second_mgr = ExecutionLockManager(tmp_path)
        new_exec_id = second_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Subsequent successful recovery",
        )
        assert new_exec_id is not None
        second_ledger = second_mgr.read_ledger()
        assert second_ledger["status"] == "in_progress"
        assert second_ledger["execution_id"] == new_exec_id
        second_mgr.cleanup()

    def test_safe_stderr_write_never_throws_on_io_failure(self, monkeypatch):
        """_safe_stderr_write swallows all exceptions raised by sys.stderr without throwing."""
        def mock_broken_pipe(*args, **kwargs):
            raise BrokenPipeError("Simulated broken pipe on stderr")

        monkeypatch.setattr(sys.stderr, "write", mock_broken_pipe)
        # Must not raise
        _safe_stderr_write("Diagnostic warning message that should not crash")

    def test_stderr_raises_during_staging_cleanup_failure(self, tmp_path: Path, monkeypatch):
        """When stderr raises during staging cleanup failure, mark_failed and lock cleanup still execute."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_abort_raise(*args, **kwargs):
            raise OSError("Staging directory deletion error")

        def mock_broken_stderr(*args, **kwargs):
            raise BrokenPipeError("Stderr stream broken")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(ArtifactStagingManager, "abort", mock_abort_raise)
        monkeypatch.setattr(sys.stderr, "write", mock_broken_stderr)

        # 1. Original execution exception remains primary
        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 2. Failure recording was attempted and succeeded in recording 'failed' status
        lock_mgr = ExecutionLockManager(reports_dir)
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "failed"
        assert "Simulated primary execution error" in ledger["error_message"]

        # 3. Final lock cleanup was attempted and resources released
        new_lock_mgr = ExecutionLockManager(reports_dir)
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Recovery after staging and stderr failure",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


    def test_stderr_raises_during_ledger_failure_reporting(self, tmp_path: Path, monkeypatch):
        """When stderr raises during mark_failed failure, lock cleanup still executes and primary exception remains."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_mark_failed_raise(self, error_message: str):
            raise OSError("Ledger write disk full")

        def mock_broken_stderr(*args, **kwargs):
            raise BrokenPipeError("Stderr stream broken")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(ExecutionLockManager, "mark_failed", mock_mark_failed_raise)
        monkeypatch.setattr(sys.stderr, "write", mock_broken_stderr)

        # 1. Original execution exception remains primary
        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 2. Staging abort was attempted and succeeded
        assert not any(reports_dir.glob(".staging_*"))

        # 3. Final lock cleanup was attempted and lock was released
        new_lock_mgr = ExecutionLockManager(reports_dir)
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Recovery after mark_failed and stderr failure",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


    def test_stderr_raises_during_entire_cleanup_sequence(self, tmp_path: Path, monkeypatch):
        """Even if stderr raises on every single write, normal failure recording and lock cleanup succeed."""
        reports_dir = tmp_path / "reports"

        def mock_verify_failure(*args, **kwargs):
            raise ValueError("Simulated primary execution error")

        def mock_broken_stderr(*args, **kwargs):
            raise IOError("Stderr is completely closed/broken")

        monkeypatch.setattr("test_evaluation.verify_baseline_integrity", mock_verify_failure)
        monkeypatch.setattr(sys.stderr, "write", mock_broken_stderr)

        # 1. Primary exception remains primary
        with pytest.raises(ValueError, match="Simulated primary execution error"):
            run_test_evaluation_pipeline(
                confirm_unblinding=True,
                reports_dir=reports_dir,
            )

        # 2. Failure recording succeeded
        lock_mgr = ExecutionLockManager(reports_dir)
        ledger = lock_mgr.read_ledger()
        assert ledger["status"] == "failed"

        # 3. Staging directory cleaned up
        assert not any(reports_dir.glob(".staging_*"))

        # 4. Lock cleanup succeeded
        new_lock_mgr = ExecutionLockManager(reports_dir)
        new_exec_id = new_lock_mgr.acquire_execution_authorization(
            confirm_unblinding=True,
            recover_interrupted=True,
            audit_reason="Recovery after total stderr failure",
        )
        assert new_exec_id is not None
        new_lock_mgr.cleanup()


class TestReportGenerationSafety:
    """Verify generate_test_report_markdown is defect-free and requires no y_test variable."""

    def test_report_generation_uses_sample_size_without_y_test(self):
        """generate_test_report_markdown must run cleanly without y_test in scope."""
        mock_master_metrics = {
            "sample_size": 10500,
            "primary_metrics": {
                "roc_auc": 0.79288,
                "pr_auc": 0.77824,
                "accuracy": 0.72771,
                "balanced_accuracy": 0.72769,
                "precision": 0.75031,
                "recall": 0.68210,
                "specificity": 0.77327,
                "f1_score": 0.71459,
                "brier_score": 0.18435,
                "log_loss": 0.55007,
            },
            "confidence_intervals_95": {
                "roc_auc": [0.78421, 0.80157],
                "pr_auc": [0.76614, 0.79035],
                "accuracy": [0.71905, 0.73620],
                "balanced_accuracy": [0.71894, 0.73626],
                "precision": [0.73888, 0.76267],
                "recall": [0.66877, 0.69564],
                "specificity": [0.76255, 0.78498],
                "f1_score": [0.70399, 0.72495],
                "brier_score": [0.18062, 0.18820],
                "log_loss": [0.54119, 0.55919],
            },
            "validation_vs_test_differences": {
                "delta_roc_auc": {"observed_delta": -0.00433, "ci_lower": -0.01584, "ci_upper": 0.00734, "spans_zero": True},
            },
            "subgroup_analysis": {},
            "calibration_assessment": {
                "calibration_slope": 0.99667,
                "calibration_intercept_joint": -0.00122,
                "calibration_in_the_large": -0.00112,
                "ece_quantile_10": 0.00682,
                "mce_quantile_10": 0.01500,
            },
            "confusion_matrix_at_050": {
                "tn": 4062,
                "fp": 1191,
                "fn": 1668,
                "tp": 3579,
            },
            "classification_derived_indicators": {
                "false_positive_rate": 0.22673,
                "false_negative_rate": 0.31790,
                "true_positive_rate": 0.68210,
                "true_negative_rate": 0.77327,
                "classification_positive_likelihood_ratio": 3.00847,
                "classification_negative_likelihood_ratio": 0.41110,
                "classification_odds_ratio": 7.31802,
            },
        }

        # Must generate report without raising NameError
        md_text = generate_test_report_markdown(
            master_metrics=mock_master_metrics,
            val_benchmark=AUTHORITATIVE_VAL_BENCHMARK,
            execution_id="test-exec-12345",
        )
        assert isinstance(md_text, str)
        assert "HeartGuard AI — Batch 3D: Final Held-Out Test Evaluation Report" in md_text
        assert "Execution ID: `test-exec-12345`" in md_text
        assert "7,641 / 10,500" in md_text
        assert "0.7929" in md_text


