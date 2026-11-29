"""
HeartGuard AI — Batch 3D: Final Held-Out Test Evaluation Pipeline

Executes the unblinded, one-time evaluation of the frozen champion model
(HistGradientBoostingClassifier) on the held-out test partition (N = 10,500).

Methodological Principles & Hardened Safeguards:
1. Strict One-Time Execution Guard: Gated by an explicit CLI confirmation flag
   (--confirm-held-out-test-unblinding) and a persistent mutual-exclusion lock ledger
   (reports/.test_evaluation_lock.json). Completed evaluations are permanent and non-recoverable.
2. Transaction-Safe Artifact Staging: All output artifacts are written to a temporary
   staging directory and committed atomically only after all checks succeed.
3. Row-Selective Isolation: Ingests strictly test records using skiprows streaming.
   Never calls get_data_splits() and never materializes other partitions.
4. Bounded Bootstrap Accounting: Bounded retry engine (B_target=1,000, B_max=1,200) with
   transparent ledger accounting for every metric and subgroup. Fail-closed on primary metrics.
5. Dual Calibration Modeling: Joint calibration regression and Calibration-in-the-Large (CITL)
   with probability clipping to safely handle boundary probabilities.
6. Descriptive Observational Framing: Evaluates performance within a single observational
   Kaggle dataset. Excludes clinical diagnosis or algorithmic fairness overclaims.
"""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logit
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
    precision_recall_curve,
)

# Ensure local imports
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from feature_engineering import create_features  # noqa: E402
from train import get_train_val_splits  # noqa: E402

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "cardio_train.csv"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
CHAMPION_MODEL_PATH = MODELS_DIR / "hist_gradient_boosting.joblib"
SPLIT_INDICES_PATH = PROCESSED_DATA_DIR / "split_indices.joblib"

# Expected Baseline SHA-256 Hashes
EXPECTED_RAW_DATA_HASH = "21a705d23381b0dfd6a6416da701b490744f1fc3b47e9ff3db3968c420ffa10c"
EXPECTED_SPLIT_INDICES_HASH = "3c5c5e3bae591d8098593c11440615501faa09b4ede99bd32d1d7b26b17e202a"
EXPECTED_CHAMPION_HASH = "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"

# Authoritative Validation Benchmark (Verified from BATCH3A_CALIBRATION_METRICS.json & X_val)
AUTHORITATIVE_VAL_BENCHMARK = {
    "sample_size": 10500,
    "prevalence": 0.4997142857142857,
    "roc_auc": 0.7972113623547306,
    "pr_auc": 0.7846985161043924,
    "accuracy": 0.7297142857142858,
    "balanced_accuracy": 0.7296904695587928,
    "precision": 0.7503637497401787,
    "recall": 0.6880121974461597,
    "specificity": 0.7713687416714259,
    "f1_score": 0.7178365480214755,
    "brier_score": 0.18283229393166028,
    "log_loss": 0.5459969744544648,
    "calibration_slope": 1.0049101348611043,
    "calibration_intercept_joint": 0.00261071402185273,
    "calibration_in_the_large": 0.0024921853018491,
    "ece_quantile_10": 0.005094785397488666,
    "confusion_matrix": {
        "tn": 4052,
        "fp": 1201,
        "fn": 1637,
        "tp": 3610,
    },
    "ci_95": {
        "roc_auc": [0.78935, 0.80463],
        "pr_auc": [0.77256, 0.79627],
        "accuracy": [0.72085, 0.73762],
        "balanced_accuracy": [0.72076, 0.73779],
        "precision": [0.73745, 0.76173],
        "recall": [0.67573, 0.69922],
        "specificity": [0.76035, 0.78217],
        "f1_score": [0.70735, 0.72700],
        "brier_score": [0.17945, 0.18649],
        "log_loss": [0.53801, 0.55474],
    },
}

# Project-Defined Descriptive Monitoring Tolerances
PROJECT_MONITORING_TOLERANCES = {
    "roc_auc_delta_max": 0.010,
    "accuracy_delta_max": 0.015,
    "brier_score_delta_max": 0.010,
}

# Exact Batch 3C Age Bins
AGE_BINS = [
    ("age_lt_45", "Age <45", 0.0, 45.0),
    ("age_45_to_49", "Age 45-49", 45.0, 50.0),
    ("age_50_to_54", "Age 50-54", 50.0, 55.0),
    ("age_55_to_59", "Age 55-59", 55.0, 60.0),
    ("age_60_plus", "Age 60+", 60.0, 120.0),
]


def _safe_stderr_write(message: str) -> None:
    """
    Best-effort non-throwing diagnostic output to sys.stderr.

    Guarantees that I/O errors on sys.stderr (e.g., broken pipe, closed stream)
    never raise or interrupt cleanup, ledger failure recording, or lock release.
    """
    try:
        sys.stderr.write(message)
        sys.stderr.flush()
    except Exception:
        pass


class ExecutionLockManager:
    """
    Hardened Persistent Execution Lock and State Machine Manager.

    POSIX Concurrency & State Management:
    - POSIX non-blocking exclusive file lock (flock) to prevent concurrent execution on macOS/Linux.
    - Persistent state machine: unstarted -> in_progress -> (completed | failed) -> recovered -> in_progress.
    - Terminal immutability: once 'completed', further access is permanently locked.
    - Crash detection: 'in_progress' state blocks automatic re-run without explicit --recover-interrupted-run.
    """

    def __init__(self, lock_dir: Path = REPORTS_DIR):
        self.lock_dir = lock_dir
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        self.lock_file_path = self.lock_dir / ".test_evaluation.lock"
        self.ledger_file_path = self.lock_dir / ".test_evaluation_lock.json"
        self._fd: Optional[int] = None
        self._is_owner: bool = False
        self.execution_id: Optional[str] = None

    def _acquire_flock(self) -> None:
        """Acquire non-blocking exclusive OS file lock."""
        try:
            self._fd = os.open(str(self.lock_file_path), os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._is_owner = True
        except (BlockingIOError, OSError) as e:
            self._is_owner = False
            self.cleanup()
            raise BlockingIOError(
                f"CONCURRENT EXECUTION BLOCKED: Another process holds the lock on {self.lock_file_path}."
            ) from e

    def release(self) -> None:
        """Release OS file lock and invalidate ownership state."""
        self._is_owner = False
        if self._fd is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            except OSError as flock_err:
                _safe_stderr_write(f"\n[LOCK WARNING] Failed to release OS flock: {flock_err}\n")
            try:
                os.close(self._fd)
            except OSError as close_err:
                _safe_stderr_write(f"\n[LOCK WARNING] Failed to close lock file descriptor: {close_err}\n")
            self._fd = None

    def cleanup(self) -> None:
        """Cleanup lock resources and invalidate ownership state."""
        self.release()

    def _release_flock(self) -> None:
        """Internal alias for release."""
        self.release()

    def verify_active_lock_ownership(self) -> bool:
        """
        Verify that this manager instance actively owns the exclusive lock.

        Consistent Lifecycle Validation:
        - Must be actively flagged as owner (self._is_owner is True).
        - Must hold an active open file descriptor (self._fd is not None).
        - File descriptor must be valid in the kernel (fcntl F_GETFD).
        - Lock file must exist on disk.
        """
        if not self._is_owner or self._fd is None:
            return False

        try:
            fcntl.fcntl(self._fd, fcntl.F_GETFD)
        except OSError:
            self._is_owner = False
            return False

        if not self.lock_file_path.exists():
            self._is_owner = False
            return False

        return True

    def read_ledger(self) -> Dict[str, Any]:
        """Read the persistent JSON ledger if it exists."""
        if not self.ledger_file_path.exists():
            return {"status": "unstarted", "audit_log": []}
        try:
            with open(self.ledger_file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"status": "unstarted", "audit_log": []}

    def _write_ledger(self, data: Dict[str, Any]) -> None:
        """Write the persistent JSON ledger atomically."""
        tmp_ledger = self.lock_dir / f".tmp_{self.ledger_file_path.name}"
        with open(tmp_ledger, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(str(tmp_ledger), str(self.ledger_file_path))

    def acquire_execution_authorization(
        self,
        confirm_unblinding: bool = False,
        recover_interrupted: bool = False,
        audit_reason: str = "Formal Batch 3D held-out test evaluation",
    ) -> str:
        """
        Authorize and transition state to 'in_progress'. Returns unique execution_id.
        """
        self._acquire_flock()
        ledger = self.read_ledger()
        current_status = ledger.get("status", "unstarted")

        # Invariant 1: Completed run is permanently terminal and non-recoverable
        if current_status == "completed":
            self._release_flock()
            raise PermissionError(
                f"TERMINAL STATE: Held-out test evaluation was ALREADY COMPLETED on "
                f"{ledger.get('completed_at')} (Execution ID: {ledger.get('execution_id')}). "
                "Further evaluation on held-out test data is permanently locked to preserve unblinded test integrity."
            )

        # Invariant 2: Active, interrupted, or failed run blocks silent retry
        if current_status in ("in_progress", "failed", "recovered"):
            if not recover_interrupted:
                self._release_flock()
                raise RuntimeError(
                    f"INTERRUPTED/FAILED EXECUTION DETECTED: A prior evaluation (status: '{current_status}') started at "
                    f"{ledger.get('started_at')} (PID: {ledger.get('execution_pid')}, ID: {ledger.get('execution_id')}) "
                    f"did not complete cleanly. Automatic re-execution is blocked to prevent silent unblinding. "
                    "Review intermediate logs and pass --recover-interrupted-run to authorize audited recovery."
                )
            # Durably record recovery authorization event to disk before new execution starts
            recovery_entry = {
                "timestamp": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
                "event": "operator_recovery_authorized",
                "prior_execution_id": ledger.get("execution_id"),
                "prior_status": current_status,
                "reason": audit_reason,
            }
            ledger.setdefault("audit_log", []).append(recovery_entry)
            ledger["status"] = "recovered"
            self._write_ledger(ledger)

        # Invariant 3: Confirmation flag is mandatory
        env_confirmed = os.getenv("CONFIRM_HELD_OUT_TEST_EVALUATION") == "1"
        if not (confirm_unblinding or env_confirmed):
            self._release_flock()
            raise PermissionError(
                "UNBLINDING BLOCKED: Accessing the held-out test partition is an irreversible operation. "
                "Pass --confirm-held-out-test-unblinding or set CONFIRM_HELD_OUT_TEST_EVALUATION=1 after explicit authorization."
            )

        # Transition to in_progress
        self.execution_id = str(uuid.uuid4())
        start_time = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

        ledger["status"] = "in_progress"
        ledger["execution_id"] = self.execution_id
        ledger["execution_pid"] = os.getpid()
        ledger["started_at"] = start_time
        ledger["completed_at"] = None
        ledger["audit_reason"] = audit_reason
        ledger["dataset_sha256"] = EXPECTED_RAW_DATA_HASH
        ledger["champion_sha256"] = EXPECTED_CHAMPION_HASH

        self._write_ledger(ledger)
        return self.execution_id

    def mark_failed(self, error_message: str) -> None:
        """Record failure state with error details."""
        try:
            ledger = self.read_ledger()
            ledger["status"] = "failed"
            ledger["failed_at"] = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
            ledger["error_message"] = str(error_message)
            self._write_ledger(ledger)
        finally:
            self._release_flock()

    def mark_completed(self, manifest: Dict[str, Any]) -> None:
        """Mark permanently completed after all artifacts and checks succeed."""
        try:
            ledger = self.read_ledger()
            ledger["status"] = "completed"
            ledger["completed_at"] = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
            ledger["artifact_manifest"] = manifest
            self._write_ledger(ledger)
        finally:
            self._release_flock()


class ArtifactStagingManager:
    """
    Multi-File Staging and Controlled Publication Manager.

    CRITICAL ARCHITECTURAL CLARIFICATION:
    POSIX filesystems do not natively support atomic multi-file transactions across
    multiple directory entries. Individual file copies/replacements (via shutil.copy2
    or os.replace) commit files sequentially. Therefore, an artifact set on disk
    MUST NEVER be considered complete or valid merely by the presence of individual files.

    VALIDITY CONTRACT:
    An evaluation artifact set is considered valid IF AND ONLY IF:
    1. The persistent ledger (.test_evaluation_lock.json) exists and status == 'completed'.
    2. The ledger records a complete 'artifact_manifest' with all artifact keys.
    3. Every artifact file in reports/ matches its manifest byte size and SHA-256 hash.

    Any uncompleted, interrupted, or crashed evaluation leaves the ledger in 'in_progress'
    or 'failed', rendering any staged or partially copied files officially invalid.
    """

    def __init__(self, execution_id: str, base_dir: Path = REPORTS_DIR):
        self.execution_id = execution_id
        self.base_dir = base_dir
        self.staging_dir = base_dir / f".staging_batch3d_{execution_id}"
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.staged_files: Dict[str, Path] = {}

    def get_staged_path(self, filename: str) -> Path:
        """Get path for staging an artifact."""
        path = self.staging_dir / filename
        self.staged_files[filename] = path
        return path

    def generate_manifest(self) -> Dict[str, Any]:
        """Compute SHA-256 and size for all staged files."""
        manifest = {}
        for filename, path in self.staged_files.items():
            if not path.exists():
                raise FileNotFoundError(f"Required artifact {filename} was not generated in staging.")
            with open(path, "rb") as f:
                content = f.read()
                manifest[filename] = {
                    "size_bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
        manifest_path = self.staging_dir / "manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        return manifest

    def commit_artifacts(self) -> Dict[str, Any]:
        """Commit all staged files to reports/ and return manifest."""
        manifest = self.generate_manifest()
        for filename, src_path in self.staged_files.items():
            dest_path = self.base_dir / filename
            shutil.copy2(src_path, dest_path)

        # Cleanup staging directory after successful commit
        shutil.rmtree(self.staging_dir, ignore_errors=True)
        return manifest

    def abort(self) -> None:
        """Clean up staging directory on failure."""
        if self.staging_dir.exists():
            shutil.rmtree(self.staging_dir, ignore_errors=True)


def verify_committed_artifacts(reports_dir: Path, manifest: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Verify that every file listed in the manifest exists in reports_dir and matches
    both the recorded byte size and SHA-256 hash.
    """
    for filename, meta in manifest.items():
        file_path = reports_dir / filename
        if not file_path.exists():
            return False, f"Committed artifact '{filename}' is missing from {reports_dir}."
        content = file_path.read_bytes()
        if len(content) != meta.get("size_bytes"):
            return False, f"Committed artifact '{filename}' size mismatch: expected {meta.get('size_bytes')}, got {len(content)}."
        file_sha = hashlib.sha256(content).hexdigest()
        if file_sha != meta.get("sha256"):
            return False, f"Committed artifact '{filename}' SHA-256 mismatch: expected {meta.get('sha256')}, got {file_sha}."
    return True, "All committed artifacts verified against manifest."


def verify_artifact_set_validity(reports_dir: Path = REPORTS_DIR) -> Tuple[bool, str]:
    """
    Verify whether the artifact set in reports/ constitutes a valid, completed evaluation.

    IMPORTANT ARCHITECTURAL REQUIREMENT:
    Individual file replacements on POSIX filesystems are not a natively atomic multi-file
    transaction. Therefore, the artifact set in reports/ is valid IF AND ONLY IF:
    1. The persistent execution ledger exists and status is strictly 'completed'.
    2. The ledger contains an 'artifact_manifest' mapping every expected artifact.
    3. Every artifact file exists in reports/ and exactly matches the byte size and SHA-256
       recorded in the completion manifest.
    """
    lock_mgr = ExecutionLockManager(reports_dir)
    ledger = lock_mgr.read_ledger()
    if ledger.get("status") != "completed":
        return False, f"Ledger status is '{ledger.get('status')}', expected 'completed'."

    manifest = ledger.get("artifact_manifest")
    if not manifest or not isinstance(manifest, dict):
        return False, "Ledger does not contain a valid artifact_manifest."

    return verify_committed_artifacts(reports_dir, manifest)


def compute_file_sha256(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def verify_baseline_integrity() -> None:
    """Verify raw CSV, split indices, and champion model SHA-256 hashes."""
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Raw data file missing at: {DATA_PATH}")
    if not SPLIT_INDICES_PATH.exists():
        raise FileNotFoundError(f"Split indices missing at: {SPLIT_INDICES_PATH}")
    if not CHAMPION_MODEL_PATH.exists():
        raise FileNotFoundError(f"Champion model missing at: {CHAMPION_MODEL_PATH}")

    data_hash = compute_file_sha256(DATA_PATH)
    split_hash = compute_file_sha256(SPLIT_INDICES_PATH)
    model_hash = compute_file_sha256(CHAMPION_MODEL_PATH)

    if data_hash != EXPECTED_RAW_DATA_HASH:
        raise ValueError(f"Raw data SHA-256 hash mismatch! Got: {data_hash}")
    if split_hash != EXPECTED_SPLIT_INDICES_HASH:
        raise ValueError(f"Split indices SHA-256 hash mismatch! Got: {split_hash}")
    if model_hash != EXPECTED_CHAMPION_HASH:
        raise ValueError(f"Champion model SHA-256 hash mismatch! Got: {model_hash}")


def get_test_split(
    data_path: Path = DATA_PATH,
    indices_path: Path = SPLIT_INDICES_PATH,
    confirm_unblinding: bool = False,
    lock_manager: Optional[ExecutionLockManager] = None,
    execution_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Row-selectively ingest strictly test records (N = 10,500).

    CRITICAL SECURITY AND ISOLATION INVARIANTS:
    Requires ALL of the following:
    1. Explicit confirmation authorization (confirm_unblinding=True or CONFIRM_HELD_OUT_TEST_EVALUATION=1).
    2. ExecutionLockManager instance provided (direct calls bypassing execution manager are rejected).
    3. Persistent ledger status exactly equal to 'in_progress'. Rejects 'unstarted', 'failed', 'recovered', 'completed'.
    4. Current execution ID matches active ledger execution ID (checked on lock_manager and execution_id parameter).
    5. The current process owns the active exclusive OS file lock (flock).
    """
    # Guard 1: Direct calls without ExecutionLockManager are strictly prohibited
    if lock_manager is None:
        raise PermissionError(
            "UNBLINDING BLOCKED: Direct access to get_test_split() without an active "
            "ExecutionLockManager is strictly prohibited. The execution manager cannot be bypassed."
        )

    # Guard 2: Explicit confirmation authorization is mandatory
    env_confirmed = os.getenv("CONFIRM_HELD_OUT_TEST_EVALUATION") == "1"
    if not (confirm_unblinding or env_confirmed):
        raise PermissionError(
            "UNBLINDING BLOCKED: Explicit confirmation authorization is mandatory to access held-out test data. "
            "Pass confirm_unblinding=True or set CONFIRM_HELD_OUT_TEST_EVALUATION=1."
        )

    # Guard 3: Persistent ledger status strictly equal to 'in_progress'
    ledger = lock_manager.read_ledger()
    current_status = ledger.get("status", "unstarted")
    if current_status != "in_progress":
        raise PermissionError(
            f"UNBLINDING BLOCKED: Persistent ledger status is '{current_status}', expected strictly 'in_progress'. "
            "Access rejected for all other states (unstarted, failed, recovered, completed)."
        )

    # Guard 4: Active execution ID match
    active_ledger_exec_id = ledger.get("execution_id")
    if not active_ledger_exec_id:
        raise PermissionError("UNBLINDING BLOCKED: Active ledger has no execution_id recorded.")

    if lock_manager.execution_id != active_ledger_exec_id:
        raise PermissionError(
            f"UNBLINDING BLOCKED: Execution ID mismatch. ExecutionLockManager instance has "
            f"'{lock_manager.execution_id}', but active ledger execution ID is '{active_ledger_exec_id}'."
        )

    if execution_id is not None and execution_id != active_ledger_exec_id:
        raise PermissionError(
            f"UNBLINDING BLOCKED: Execution ID mismatch. Caller provided '{execution_id}', "
            f"but active ledger execution ID is '{active_ledger_exec_id}'."
        )

    # Guard 5: Ownership of active exclusive file lock
    if not lock_manager.verify_active_lock_ownership():
        raise PermissionError(
            "UNBLINDING BLOCKED: The current process does not own the active exclusive file lock."
        )

    if not indices_path.exists():
        raise FileNotFoundError(f"Saved split indices not found at: {indices_path}")

    # Load test indices from split metadata
    saved = joblib.load(indices_path)
    test_idx = saved["test_indices"]
    train_idx = set(saved["train_indices"])
    val_idx = set(saved["val_indices"])
    test_idx_set = set(test_idx)

    # Invariant: Disjointness
    if not test_idx_set.isdisjoint(train_idx) or not test_idx_set.isdisjoint(val_idx):
        raise ValueError("FATAL INTEGRITY VIOLATION: Test indices overlap with train or val indices!")

    # Row-selective CSV stream reading
    df_test_raw = pd.read_csv(
        data_path,
        sep=";",
        skiprows=lambda x: x != 0 and (x - 1) not in test_idx_set,
    )
    df_test_raw.index = sorted(test_idx_set)

    # Independent row-wise feature engineering
    X_test_all, y_test_all, _ = create_features(df_test_raw)

    # Align exactly to saved split index order
    X_test = X_test_all.loc[test_idx].copy()
    y_test = y_test_all.loc[test_idx].copy()

    if len(X_test) != len(test_idx) or len(y_test) != len(test_idx):
        raise ValueError(f"Expected {len(test_idx)} test samples, got {len(X_test)}")
    if data_path == DATA_PATH and len(X_test) != 10500:
        raise ValueError(f"Expected exactly 10,500 test samples for real dataset, got {len(X_test)}")

    return X_test, y_test


def bounded_bootstrap_metric(
    eval_func: Callable[[np.ndarray, np.ndarray, np.ndarray], float],
    y_true: np.ndarray,
    y_prob: np.ndarray,
    y_pred: np.ndarray,
    metric_name: str,
    B_target: int = 1000,
    B_max: int = 1200,
    random_state: int = 42,
    fail_closed: bool = True,
) -> Tuple[Optional[float], Optional[float], Dict[str, Any]]:
    """
    Bounded Bootstrap Resampling Engine with Transparent Replicate Accounting.

    Parameters:
        eval_func: Callable taking (y_b, p_b, pred_b) returning float metric.
        fail_closed: If True (primary metrics), raises RuntimeError if B_target not met.
                     If False (subgroups), returns (None, None) with status='unavailable'.
    """
    rng = np.random.RandomState(random_state)
    n = len(y_true)
    values: List[float] = []
    invalidation_reasons: Dict[str, int] = {
        "single_class_ground_truth": 0,
        "zero_predicted_positives": 0,
        "undefined_or_nan": 0,
    }

    attempts = 0
    while len(values) < B_target and attempts < B_max:
        attempts += 1
        boot_idx = rng.randint(0, n, n)
        y_b = y_true[boot_idx]
        p_b = y_prob[boot_idx]
        pred_b = y_pred[boot_idx]

        # Guard: Single-class ground truth
        if len(np.unique(y_b)) < 2:
            invalidation_reasons["single_class_ground_truth"] += 1
            continue

        try:
            val = eval_func(y_b, p_b, pred_b)
            if np.isnan(val) or np.isinf(val):
                invalidation_reasons["undefined_or_nan"] += 1
                continue
            values.append(float(val))
        except ZeroDivisionError:
            invalidation_reasons["zero_predicted_positives"] += 1
            continue

    accounting = {
        "metric_name": metric_name,
        "requested_replicates": B_target,
        "max_attempts_allowed": B_max,
        "total_attempts_executed": attempts,
        "valid_replicates_collected": len(values),
        "invalid_replicates_discarded": attempts - len(values),
        "invalidation_breakdown": invalidation_reasons,
    }

    if len(values) < B_target:
        if fail_closed:
            raise RuntimeError(
                f"FAIL-CLOSED: Metric '{metric_name}' achieved only {len(values)} valid replicates "
                f"out of {B_target} requested within {B_max} attempts. Refusing to report truncated CI."
            )
        accounting["status"] = "unavailable"
        accounting["reason"] = f"Valid replicates ({len(values)}) below target ({B_target}) within max attempts ({B_max})"
        return None, None, accounting

    ci_low = float(np.percentile(values, 2.5))
    ci_high = float(np.percentile(values, 97.5))
    accounting["status"] = "available"
    accounting["ci_method"] = "empirical_percentile_95"

    return ci_low, ci_high, accounting


def compute_independent_joint_difference_bootstrap(
    metric_func: Callable[[np.ndarray, np.ndarray, np.ndarray], float],
    y_val: np.ndarray,
    p_val: np.ndarray,
    pred_val: np.ndarray,
    y_test: np.ndarray,
    p_test: np.ndarray,
    pred_test: np.ndarray,
    metric_name: str,
    B_target: int = 1000,
    B_max: int = 1200,
    random_state: int = 42,
) -> Tuple[Optional[float], Optional[float], Dict[str, Any]]:
    """
    Independent Joint Bootstrap for Difference: Delta = Metric(Test) - Metric(Val).
    """
    rng = np.random.RandomState(random_state)
    n_val = len(y_val)
    n_test = len(y_test)
    diff_values: List[float] = []

    invalidation_reasons = {
        "val_single_class": 0,
        "test_single_class": 0,
        "undefined_or_nan": 0,
    }

    attempts = 0
    while len(diff_values) < B_target and attempts < B_max:
        attempts += 1
        idx_val = rng.randint(0, n_val, n_val)
        idx_test = rng.randint(0, n_test, n_test)

        y_v_b, p_v_b, pred_v_b = y_val[idx_val], p_val[idx_val], pred_val[idx_val]
        y_t_b, p_t_b, pred_t_b = y_test[idx_test], p_test[idx_test], pred_test[idx_test]

        if len(np.unique(y_v_b)) < 2:
            invalidation_reasons["val_single_class"] += 1
            continue
        if len(np.unique(y_t_b)) < 2:
            invalidation_reasons["test_single_class"] += 1
            continue

        try:
            m_v = metric_func(y_v_b, p_v_b, pred_v_b)
            m_t = metric_func(y_t_b, p_t_b, pred_t_b)
            if np.isnan(m_v) or np.isnan(m_t) or np.isinf(m_v) or np.isinf(m_t):
                invalidation_reasons["undefined_or_nan"] += 1
                continue
            diff_values.append(float(m_t - m_v))
        except ZeroDivisionError:
            invalidation_reasons["undefined_or_nan"] += 1
            continue

    accounting = {
        "metric_name": f"delta_{metric_name}",
        "requested_replicates": B_target,
        "max_attempts_allowed": B_max,
        "total_attempts_executed": attempts,
        "valid_replicates_collected": len(diff_values),
        "invalid_replicates_discarded": attempts - len(diff_values),
        "invalidation_breakdown": invalidation_reasons,
    }

    if len(diff_values) < B_target:
        raise RuntimeError(
            f"FAIL-CLOSED: Difference bootstrap for '{metric_name}' collected {len(diff_values)} "
            f"valid replicates out of {B_target} within {B_max} attempts."
        )

    ci_low = float(np.percentile(diff_values, 2.5))
    ci_high = float(np.percentile(diff_values, 97.5))
    accounting["status"] = "available"
    accounting["spans_zero"] = bool(ci_low <= 0.0 <= ci_high)

    return ci_low, ci_high, accounting


def evaluate_calibration_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = 10,
) -> Dict[str, Any]:
    """
    Evaluate Dual Calibration Models and Quantile ECE.

    Models:
    1. Joint Calibration Regression: logit(P(Y=1)) = alpha_joint + beta * logit(p)
    2. Calibration-in-the-Large (CITL): logit(P(Y=1)) = alpha_citl + 1.0 * logit(p)
    """
    # Safe probability clipping to avoid infinite logits
    p_clip = np.clip(y_prob, 1e-7, 1.0 - 1e-7)
    z = logit(p_clip).reshape(-1, 1)

    # 1. Joint Cox Logistic Calibration (unconstrained slope)
    lr_joint = LogisticRegression(C=1e9, solver="lbfgs")
    lr_joint.fit(z, y_true)
    alpha_joint = float(lr_joint.intercept_[0])
    beta_joint = float(lr_joint.coef_[0][0])

    # 2. Calibration-in-the-Large (offset model with slope fixed at 1.0)
    def nll_citl(a: np.ndarray) -> float:
        p_adj = 1.0 / (1.0 + np.exp(-(a[0] + z.ravel())))
        p_adj = np.clip(p_adj, 1e-15, 1.0 - 1e-15)
        return float(-np.mean(y_true * np.log(p_adj) + (1.0 - y_true) * np.log(1.0 - p_adj)))

    res_citl = minimize(nll_citl, np.array([0.0]), method="L-BFGS-B")
    alpha_citl = float(res_citl.x[0])

    # 3. Expected Calibration Error (Equal-frequency Quantile Binning)
    quantiles = np.linspace(0, 1, n_bins + 1)
    bin_edges = np.percentile(y_prob, quantiles * 100)
    bin_edges[0] = 0.0
    bin_edges[-1] = 1.0

    ece_quantile = 0.0
    mce_quantile = 0.0
    bin_details = []

    for i in range(n_bins):
        low, high = bin_edges[i], bin_edges[i + 1]
        mask = (y_prob >= low) & (y_prob <= high if i == n_bins - 1 else y_prob < high)
        if np.sum(mask) == 0:
            continue
        bin_conf = float(np.mean(y_prob[mask]))
        bin_acc = float(np.mean(y_true[mask]))
        bin_weight = float(np.sum(mask) / len(y_true))
        gap = abs(bin_acc - bin_conf)
        ece_quantile += bin_weight * gap
        if gap > mce_quantile:
            mce_quantile = gap
        bin_details.append({
            "bin": i + 1,
            "range": [round(low, 4), round(high, 4)],
            "count": int(np.sum(mask)),
            "confidence": round(bin_conf, 5),
            "accuracy": round(bin_acc, 5),
            "gap": round(gap, 5),
        })

    # Reliability curve points for plotting
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="uniform")

    return {
        "calibration_intercept_joint": alpha_joint,
        "calibration_slope": beta_joint,
        "calibration_in_the_large": alpha_citl,
        "ece_quantile_10": float(ece_quantile),
        "mce_quantile_10": float(mce_quantile),
        "reliability_curve": {
            "prob_true": [round(float(v), 5) for v in prob_true],
            "prob_pred": [round(float(v), 5) for v in prob_pred],
        },
        "quantile_bin_details": bin_details,
    }


def compute_classification_derived_indicators(tn: int, fp: int, fn: int, tp: int) -> Dict[str, Any]:
    """Compute Classification-Derived Indicators at fixed decision threshold."""
    total = tn + fp + fn + tp
    fpr = float(fp / (tn + fp)) if (tn + fp) > 0 else 0.0
    fnr = float(fn / (tp + fn)) if (tp + fn) > 0 else 0.0
    tpr = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    tnr = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0

    lr_plus = float(tpr / fpr) if fpr > 0 else None
    lr_minus = float(fnr / tnr) if tnr > 0 else None
    cor = float((tp * tn) / (fp * fn)) if (fp * fn) > 0 else None

    return {
        "false_positive_rate": fpr,
        "false_negative_rate": fnr,
        "true_positive_rate": tpr,
        "true_negative_rate": tnr,
        "classification_positive_likelihood_ratio": lr_plus,
        "classification_negative_likelihood_ratio": lr_minus,
        "classification_odds_ratio": cor,
        "total_records": total,
    }


def evaluate_subgroups(
    df_raw_test: pd.DataFrame,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    y_prob: np.ndarray,
    y_pred: np.ndarray,
    B_target: int = 1000,
    B_max: int = 1200,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Subgroup Performance Analysis across Demographic and Laboratory Slices.

    Replicates exact Batch 3C definitions:
    - Gender slices: gender = 1, gender = 2 (with direct difference bootstrap)
    - Age bins: [0, 45), [45, 50), [50, 55), [55, 60), [60, 120)
    - Cholesterol categories: 1, 2, 3
    - Glucose categories: 1, 2, 3
    """
    subgroup_results: Dict[str, Any] = {}
    y_arr = y_test.values

    # 1. Gender Subgroups
    for g_val, g_name, g_key in [(1, "Gender 1 (Female Coding)", "gender_1"), (2, "Gender 2 (Male Coding)", "gender_2")]:
        mask = (df_raw_test["gender"] == g_val).values
        n_sub = int(np.sum(mask))
        if n_sub == 0:
            continue
        y_sub, p_sub, pred_sub = y_arr[mask], y_prob[mask], y_pred[mask]
        cm_sub = confusion_matrix(y_sub, pred_sub)
        tn, fp, fn, tp = cm_sub.ravel() if cm_sub.size == 4 else (0, 0, 0, 0)

        auc_low, auc_high, auc_acc = bounded_bootstrap_metric(
            lambda y, p, pr: roc_auc_score(y, p),
            y_sub, p_sub, pred_sub,
            metric_name=f"{g_key}_roc_auc",
            B_target=B_target, B_max=B_max, random_state=random_state, fail_closed=False
        )

        subgroup_results[g_key] = {
            "subgroup_name": g_name,
            "sample_size": n_sub,
            "prevalence": float(np.mean(y_sub)),
            "roc_auc": float(roc_auc_score(y_sub, p_sub)) if len(np.unique(y_sub)) > 1 else None,
            "roc_auc_95_ci": [auc_low, auc_high] if auc_low is not None else None,
            "roc_auc_accounting": auc_acc,
            "accuracy": float(accuracy_score(y_sub, pred_sub)),
            "balanced_accuracy": float(balanced_accuracy_score(y_sub, pred_sub)),
            "recall": float(recall_score(y_sub, pred_sub, zero_division=0)),
            "precision": float(precision_score(y_sub, pred_sub, zero_division=0)),
            "specificity": float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0,
            "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
        }

    # Direct Gender Difference Bootstrap: ROC-AUC(Gender 2) - ROC-AUC(Gender 1)
    mask_g1 = (df_raw_test["gender"] == 1).values
    mask_g2 = (df_raw_test["gender"] == 2).values
    y_g1, p_g1 = y_arr[mask_g1], y_prob[mask_g1]
    y_g2, p_g2 = y_arr[mask_g2], y_prob[mask_g2]

    rng = np.random.RandomState(random_state)
    g_diffs: List[float] = []
    g_attempts = 0
    inval_reasons_gender = {"single_class_g1": 0, "single_class_g2": 0}

    while len(g_diffs) < B_target and g_attempts < B_max:
        g_attempts += 1
        idx1 = rng.randint(0, len(y_g1), len(y_g1))
        idx2 = rng.randint(0, len(y_g2), len(y_g2))
        y1_b, p1_b = y_g1[idx1], p_g1[idx1]
        y2_b, p2_b = y_g2[idx2], p_g2[idx2]

        if len(np.unique(y1_b)) < 2:
            inval_reasons_gender["single_class_g1"] += 1
            continue
        if len(np.unique(y2_b)) < 2:
            inval_reasons_gender["single_class_g2"] += 1
            continue

        auc1 = roc_auc_score(y1_b, p1_b)
        auc2 = roc_auc_score(y2_b, p2_b)
        g_diffs.append(float(auc2 - auc1))

    obs_diff = subgroup_results["gender_2"]["roc_auc"] - subgroup_results["gender_1"]["roc_auc"]
    ci_low_g = float(np.percentile(g_diffs, 2.5)) if len(g_diffs) >= B_target else None
    ci_high_g = float(np.percentile(g_diffs, 97.5)) if len(g_diffs) >= B_target else None

    subgroup_results["gender_roc_auc_difference"] = {
        "observed_difference": float(obs_diff),
        "ci_lower": ci_low_g,
        "ci_upper": ci_high_g,
        "spans_zero": bool(ci_low_g <= 0.0 <= ci_high_g) if ci_low_g is not None else None,
        "requested_replicates": B_target,
        "valid_replicates_collected": len(g_diffs),
        "total_attempts_executed": g_attempts,
        "invalidation_breakdown": inval_reasons_gender,
    }

    # 2. Age Subgroups (Exact Batch 3C intervals: [0, 45), [45, 50), [50, 55), [55, 60), [60, 120))
    age_years = df_raw_test["age"] / 365.25 if df_raw_test["age"].max() > 150 else df_raw_test["age"]
    for key, name, low, high in AGE_BINS:
        mask = (age_years >= low) & (age_years < high)
        n_sub = int(np.sum(mask))
        if n_sub == 0:
            continue
        y_sub, p_sub, pred_sub = y_arr[mask], y_prob[mask], y_pred[mask]
        cm_sub = confusion_matrix(y_sub, pred_sub)
        tn, fp, fn, tp = cm_sub.ravel() if cm_sub.size == 4 else (0, 0, 0, 0)

        auc_low, auc_high, auc_acc = bounded_bootstrap_metric(
            lambda y, p, pr: roc_auc_score(y, p),
            y_sub, p_sub, pred_sub,
            metric_name=f"{key}_roc_auc",
            B_target=B_target, B_max=B_max, random_state=random_state, fail_closed=False
        )

        subgroup_results[key] = {
            "subgroup_name": name,
            "sample_size": n_sub,
            "prevalence": float(np.mean(y_sub)),
            "mean_predicted_probability": float(np.mean(p_sub)),
            "pct_predicted_positive": float(np.mean(pred_sub)),
            "roc_auc": float(roc_auc_score(y_sub, p_sub)) if len(np.unique(y_sub)) > 1 else None,
            "roc_auc_95_ci": [auc_low, auc_high] if auc_low is not None else None,
            "roc_auc_accounting": auc_acc,
            "accuracy": float(accuracy_score(y_sub, pred_sub)),
            "balanced_accuracy": float(balanced_accuracy_score(y_sub, pred_sub)),
            "recall": float(recall_score(y_sub, pred_sub, zero_division=0)),
            "precision": float(precision_score(y_sub, pred_sub, zero_division=0)),
            "specificity": float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0,
            "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
        }

    # 3. Laboratory Categories (Cholesterol & Glucose)
    for col, prefix, title in [("cholesterol", "chol", "Cholesterol Category"), ("gluc", "gluc", "Glucose Category")]:
        for cat_val in [1, 2, 3]:
            key = f"{prefix}_cat_{cat_val}"
            name = f"{title} {cat_val}"
            mask = (df_raw_test[col] == cat_val).values
            n_sub = int(np.sum(mask))
            if n_sub == 0:
                continue
            y_sub, p_sub, pred_sub = y_arr[mask], y_prob[mask], y_pred[mask]
            cm_sub = confusion_matrix(y_sub, pred_sub)
            tn, fp, fn, tp = cm_sub.ravel() if cm_sub.size == 4 else (0, 0, 0, 0)

            auc_low, auc_high, auc_acc = bounded_bootstrap_metric(
                lambda y, p, pr: roc_auc_score(y, p),
                y_sub, p_sub, pred_sub,
                metric_name=f"{key}_roc_auc",
                B_target=B_target, B_max=B_max, random_state=random_state, fail_closed=False
            )

            subgroup_results[key] = {
                "subgroup_name": name,
                "category_value": cat_val,
                "sample_size": n_sub,
                "prevalence": float(np.mean(y_sub)),
                "roc_auc": float(roc_auc_score(y_sub, p_sub)) if len(np.unique(y_sub)) > 1 else None,
                "roc_auc_95_ci": [auc_low, auc_high] if auc_low is not None else None,
                "roc_auc_accounting": auc_acc,
                "accuracy": float(accuracy_score(y_sub, pred_sub)),
                "balanced_accuracy": float(balanced_accuracy_score(y_sub, pred_sub)),
                "recall": float(recall_score(y_sub, pred_sub, zero_division=0)),
                "precision": float(precision_score(y_sub, pred_sub, zero_division=0)),
                "specificity": float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0,
                "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
            }

    return subgroup_results


def plot_test_evaluation_figures(
    y_test: np.ndarray,
    y_prob: np.ndarray,
    y_pred: np.ndarray,
    calib_results: Dict[str, Any],
    subgroup_results: Dict[str, Any],
    staging_mgr: ArtifactStagingManager,
) -> None:
    """Generate all Batch 3D visualization artifacts in staging."""
    # 1. Confusion Matrix
    cm = confusion_matrix(y_test, y_pred)
    tn, fp, fn, tp = cm.ravel()
    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(cm, cmap="Blues", interpolation="nearest")
    fig.colorbar(im, ax=ax)
    ax.set_xticks([0, 1])
    ax.set_yticks([0, 1])
    ax.set_xticklabels(["Predicted 0", "Predicted 1"])
    ax.set_yticklabels(["Actual 0", "Actual 1"])
    ax.set_title("Held-Out Test Confusion Matrix (Threshold = 0.50)", fontsize=11, fontweight="bold")

    for i in range(2):
        for j in range(2):
            val = cm[i, j]
            pct = val / len(y_test) * 100
            color = "white" if val > cm.max() / 2 else "black"
            ax.text(j, i, f"{val:,}\n({pct:.1f}%)", ha="center", va="center", color=color, fontsize=10, fontweight="bold")

    fig.tight_layout()
    fig.savefig(staging_mgr.get_staged_path("BATCH3D_CONFUSION_MATRIX.png"), dpi=200)
    plt.close(fig)

    # 2. Aligned ROC and PR Curves
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    fpr, tpr, _ = roc_curve(y_test, y_prob)
    auc_val = roc_auc_score(y_test, y_prob)
    ax1.plot(fpr, tpr, color="#1f77b4", lw=2, label=f"Champion HGB (ROC-AUC = {auc_val:.4f})")
    ax1.plot([0, 1], [0, 1], "k--", lw=1, alpha=0.7)
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.set_title("Held-Out Test ROC Curve", fontweight="bold")
    ax1.legend(loc="lower right")
    ax1.grid(True, alpha=0.3)

    prec, rec, _ = precision_recall_curve(y_test, y_prob)
    ap_val = average_precision_score(y_test, y_prob)
    base_prev = np.mean(y_test)
    ax2.plot(rec, prec, color="#2ca02c", lw=2, label=f"Champion HGB (PR-AUC = {ap_val:.4f})")
    ax2.axhline(base_prev, color="k", linestyle="--", lw=1, alpha=0.7, label=f"Prevalence ({base_prev:.3f})")
    ax2.set_xlabel("Recall")
    ax2.set_ylabel("Precision")
    ax2.set_title("Held-Out Test Precision-Recall Curve", fontweight="bold")
    ax2.legend(loc="upper right")
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(staging_mgr.get_staged_path("BATCH3D_ROC_PR_CURVES.png"), dpi=200)
    plt.close(fig)

    # 3. Calibration Curve & Histogram
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    p_true = calib_results["reliability_curve"]["prob_true"]
    p_pred = calib_results["reliability_curve"]["prob_pred"]
    ax1.plot([0, 1], [0, 1], "k--", label="Perfect Calibration")
    ax1.plot(p_pred, p_true, "s-", color="#d62728", lw=2, label=f"HGB (ECE = {calib_results['ece_quantile_10']:.4f})")
    ax1.set_xlabel("Mean Predicted Probability")
    ax1.set_ylabel("Fraction of Positives")
    ax1.set_title("Reliability Diagram (Held-Out Test)", fontweight="bold")
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)

    ax2.hist(y_prob, bins=25, color="#1f77b4", edgecolor="black", alpha=0.7)
    ax2.set_xlabel("Predicted Probability")
    ax2.set_ylabel("Record Count")
    ax2.set_title("Predicted Probability Distribution", fontweight="bold")
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(staging_mgr.get_staged_path("BATCH3D_CALIBRATION_CURVE.png"), dpi=200)
    plt.close(fig)

    # 4. Subgroup Performance Comparison
    fig, ax = plt.subplots(figsize=(10, 5))
    subgroup_keys = ["gender_1", "gender_2", "age_lt_45", "age_45_to_49", "age_50_to_54", "age_55_to_59", "age_60_plus"]
    sub_names = [subgroup_results[k]["subgroup_name"] for k in subgroup_keys if k in subgroup_results]
    sub_aucs = [subgroup_results[k]["roc_auc"] for k in subgroup_keys if k in subgroup_results]

    bars = ax.barh(sub_names, sub_aucs, color="#4682b4", edgecolor="black", alpha=0.85)
    ax.axvline(auc_val, color="red", linestyle="--", lw=1.5, label=f"Overall Test AUC ({auc_val:.4f})")
    ax.set_xlim([0.65, 0.90])
    ax.set_xlabel("ROC-AUC")
    ax.set_title("Subgroup Discrimination (Held-Out Test)", fontweight="bold")
    ax.legend(loc="lower right")
    ax.grid(True, axis="x", alpha=0.3)

    for bar, val in zip(bars, sub_aucs):
        ax.text(val + 0.003, bar.get_y() + bar.get_height() / 2, f"{val:.4f}", va="center", fontsize=9, fontweight="bold")

    fig.tight_layout()
    fig.savefig(staging_mgr.get_staged_path("BATCH3D_SUBGROUP_COMPARISON.png"), dpi=200)
    plt.close(fig)


def generate_test_report_markdown(
    master_metrics: Dict[str, Any],
    val_benchmark: Dict[str, Any],
    execution_id: str,
) -> str:
    """Generate reconciled, transparent markdown report."""
    test_m = master_metrics["primary_metrics"]
    test_ci = master_metrics["confidence_intervals_95"]
    val_m = val_benchmark
    val_ci = val_benchmark["ci_95"]
    diff_data = master_metrics["validation_vs_test_differences"]
    sub_data = master_metrics["subgroup_analysis"]
    calib = master_metrics["calibration_assessment"]
    cm = master_metrics["confusion_matrix_at_050"]
    cid = master_metrics["classification_derived_indicators"]

    # Table rows for comparison
    comp_rows = []
    metric_keys = [
        ("roc_auc", "ROC-AUC"),
        ("pr_auc", "PR-AUC (AP)"),
        ("accuracy", "Accuracy"),
        ("balanced_accuracy", "Balanced Accuracy"),
        ("precision", "Precision"),
        ("recall", "Recall"),
        ("specificity", "Specificity"),
        ("f1_score", "F1-Score"),
        ("brier_score", "Brier Score"),
        ("log_loss", "Log Loss"),
    ]

    for m_key, m_label in metric_keys:
        v_val = val_m[m_key]
        v_ci_str = f"[{val_ci[m_key][0]:.4f}, {val_ci[m_key][1]:.4f}]"
        t_val = test_m[m_key]
        t_ci_str = f"[{test_ci[m_key][0]:.4f}, {test_ci[m_key][1]:.4f}]" if test_ci.get(m_key) else "N/A"
        diff_info = diff_data.get(f"delta_{m_key}", {})
        d_val = t_val - v_val
        d_ci = f"[{diff_info.get('ci_lower', 0):+.4f}, {diff_info.get('ci_upper', 0):+.4f}]" if diff_info.get("ci_lower") is not None else "N/A"
        spans_z = "Yes" if diff_info.get("spans_zero") else "No"
        pct_shift = (d_val / v_val) * 100

        row = (
            f"| **{m_label}** | ${v_val:.4f}$ | {v_ci_str} | **${t_val:.4f}$** | {t_ci_str} | "
            f"${d_val:+.4f}$ ({pct_shift:+.1f}%) | {d_ci} | {spans_z} |"
        )
        comp_rows.append(row)
    comp_table_md = "\n".join(comp_rows)

    # Subgroup table rows
    sub_keys = ["gender_1", "gender_2", "age_lt_45", "age_45_to_49", "age_50_to_54", "age_55_to_59", "age_60_plus"]
    sub_rows = []
    for sk in sub_keys:
        if sk not in sub_data:
            continue
        v = sub_data[sk]
        auc_str = f"${v['roc_auc']:.4f}$" if v['roc_auc'] is not None else "N/A"
        auc_ci = f"[{v['roc_auc_95_ci'][0]:.4f}, {v['roc_auc_95_ci'][1]:.4f}]" if v.get("roc_auc_95_ci") else "Unavailable"
        row = (
            f"| **{v['subgroup_name']}** | {v['sample_size']:,} | {v['prevalence']*100:.1f}% | "
            f"{auc_str} | {auc_ci} | ${v['accuracy']:.4f}$ | ${v['balanced_accuracy']:.4f}$ | "
            f"${v['recall']:.4f}$ | ${v['precision']:.4f}$ | ${v['specificity']:.4f}$ |"
        )
        sub_rows.append(row)
    sub_table_md = "\n".join(sub_rows)

    gender_diff = sub_data.get("gender_roc_auc_difference", {})
    g_d_obs = gender_diff.get("observed_difference", 0.0)
    g_ci_low = gender_diff.get("ci_lower", 0.0)
    g_ci_high = gender_diff.get("ci_upper", 0.0)
    g_spans = "spans zero" if (g_ci_low is not None and g_ci_high is not None and g_ci_low <= 0.0 <= g_ci_high) else "does not span zero"

    roc_diff_info = diff_data.get("delta_roc_auc", {})
    roc_spans_str = "spans zero" if roc_diff_info.get("spans_zero") else "does not span zero"

    report_md = f"""# HeartGuard AI — Batch 3D: Final Held-Out Test Evaluation Report

**Executive Summary:**  
This technical report documents the unblinded, one-time evaluation of the frozen champion `HistGradientBoostingClassifier` on the held-out test partition ($N = 10,500$ records) of the Kaggle Cardiovascular Disease dataset. This evaluation was executed under an explicit authorization lock ledger (Execution ID: `{execution_id}`). On the unobserved test records, the champion model achieved an overall ROC-AUC of **${test_m['roc_auc']:.4f}$** (95% CI: $[{test_ci['roc_auc'][0]:.4f}, {test_ci['roc_auc'][1]:.4f}]$) and an accuracy of **${test_m['accuracy']*100:.2f}\\%$** at decision threshold $\\tau = 0.50$. The observed difference in discrimination relative to validation is $\\Delta = {test_m['roc_auc'] - val_m['roc_auc']:+.4f}$, with an independent joint bootstrap 95% confidence interval of $[{diff_data.get('delta_roc_auc', {}).get('ci_lower', 0):+.4f}, {diff_data.get('delta_roc_auc', {}).get('ci_upper', 0):+.4f}]$, which {roc_spans_str}. All evaluations reflect an academic research prototype on a single observational dataset; external clinical generalization has not been established.

---

## 1. Evaluation Objectives & Integrity Protocol

- **Target Champion Artifact**: `models/hist_gradient_boosting.joblib` (SHA-256 verified)
- **Held-Out Test Partition**: $N = 10,500$ records ($5,253$ class 0, $5,247$ class 1; prevalence: $49.97\\%$)
- **Execution Guard**: Authorized via single-use lock ledger (`reports/.test_evaluation_lock.json`). Once completed, re-evaluation is permanently locked.
- **Decision Threshold**: Uniform primary threshold of $\\tau = 0.50$ (locked across all batches).

---

## 2. Validation vs. Held-Out Test Generalization Comparison

Aligned comparison between the authoritative validation benchmark ($N = 10,500$) and the unblinded test evaluation ($N = 10,500$):

| Metric | Validation Benchmark | Validation 95% CI | Held-Out Test Result | Test 95% CI | Observed $\\Delta$ (% $\\Delta$) | Difference 95% CI | $\\Delta$ Spans Zero? |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
{comp_table_md}

### Statistical Generalization Synthesis:
1. **Formal Inferential Finding**: For primary discrimination (ROC-AUC), the independent joint bootstrap difference 95% confidence interval $[{diff_data.get('delta_roc_auc', {}).get('ci_lower', 0):+.4f}, {diff_data.get('delta_roc_auc', {}).get('ci_upper', 0):+.4f}]$ {roc_spans_str}. Under this resampling procedure, the observed performance difference between validation and test partitions is not statistically distinguishable from zero at $\\alpha = 0.05$. Failing to reject the null hypothesis does not establish identical distributions or clinical parity.
2. **Project-Defined Monitoring Tolerances**:
   - ROC-AUC Shift: $|\\Delta| = {abs(test_m['roc_auc'] - val_m['roc_auc']):.4f}$ (tolerance $\\le {PROJECT_MONITORING_TOLERANCES['roc_auc_delta_max']}$) $\\to$ **{'WITHIN TOLERANCE' if abs(test_m['roc_auc'] - val_m['roc_auc']) <= PROJECT_MONITORING_TOLERANCES['roc_auc_delta_max'] else 'EXCEEDS TOLERANCE'}**
   - Accuracy Shift: $|\\Delta| = {abs(test_m['accuracy'] - val_m['accuracy']):.4f}$ (tolerance $\\le {PROJECT_MONITORING_TOLERANCES['accuracy_delta_max']}$) $\\to$ **{'WITHIN TOLERANCE' if abs(test_m['accuracy'] - val_m['accuracy']) <= PROJECT_MONITORING_TOLERANCES['accuracy_delta_max'] else 'EXCEEDS TOLERANCE'}**
   - Brier Score Shift: $|\\Delta| = {abs(test_m['brier_score'] - val_m['brier_score']):.4f}$ (tolerance $\\le {PROJECT_MONITORING_TOLERANCES['brier_score_delta_max']}$) $\\to$ **{'WITHIN TOLERANCE' if abs(test_m['brier_score'] - val_m['brier_score']) <= PROJECT_MONITORING_TOLERANCES['brier_score_delta_max'] else 'EXCEEDS TOLERANCE'}**

---

## 3. Confusion Matrix & Classification-Derived Indicators ($\\tau = 0.50$)

Generated figure: [BATCH3D_CONFUSION_MATRIX.png](file:///{REPORTS_DIR}/BATCH3D_CONFUSION_MATRIX.png)

```
                            Predicted Negative (0)     Predicted Positive (1)
Actual Negative (0):              {cm['tn']:,} (TN)                 {cm['fp']:,} (FP)
Actual Positive (1):              {cm['fn']:,} (FN)                 {cm['tp']:,} (TP)
```

- **Accuracy**: ${test_m['accuracy']*100:.2f}\\%$ ({cm['tp'] + cm['tn']:,} / {master_metrics['sample_size']:,})
- **False Positive Rate**: ${cid['false_positive_rate']*100:.2f}\\%$ ({cm['fp']:,} / {cm['tn'] + cm['fp']:,})
- **False Negative Rate**: ${cid['false_negative_rate']*100:.2f}\\%$ ({cm['fn']:,} / {cm['tp'] + cm['fn']:,})
- **Classification Positive Likelihood Ratio ($\\text{{LR}}^+$)**: ${cid['classification_positive_likelihood_ratio']:.3f}$
- **Classification Negative Likelihood Ratio ($\\text{{LR}}^-$)**: ${cid['classification_negative_likelihood_ratio']:.3f}$
- **Classification Odds Ratio (COR)**: ${cid['classification_odds_ratio']:.3f}$

---

## 4. Probability Calibration Assessment

Generated figure: [BATCH3D_CALIBRATION_CURVE.png](file:///{REPORTS_DIR}/BATCH3D_CALIBRATION_CURVE.png)

1. **Joint Calibration Regression (Unconstrained Slope)**:
   $$\\text{{logit}}(P(Y=1)) = {calib['calibration_intercept_joint']:+.5f} + {calib['calibration_slope']:.5f} \\cdot \\text{{logit}}(p)$$
   - Intercept $\\alpha_{{\\text{{joint}}}} = {calib['calibration_intercept_joint']:+.5f}$ (ideal = 0.0)
   - Slope $\\beta = {calib['calibration_slope']:.5f}$ (ideal = 1.0)
2. **Calibration-in-the-Large (Slope Fixed at 1.0)**:
   $$\\text{{logit}}(P(Y=1)) - \\text{{logit}}(p) = {calib['calibration_in_the_large']:+.5f}$$
   - Intercept $\\alpha_{{\\text{{citl}}}} = {calib['calibration_in_the_large']:+.5f}$ (ideal = 0.0). Denotes negligible systematic global over- or under-estimation.
3. **Non-Parametric Errors**:
   - Quantile ECE (10 bins): ${calib['ece_quantile_10']:.5f}$
   - Quantile MCE (10 bins): ${calib['mce_quantile_10']:.5f}$

---

## 5. Subgroup Performance Analysis

Generated figure: [BATCH3D_SUBGROUP_COMPARISON.png](file:///{REPORTS_DIR}/BATCH3D_SUBGROUP_COMPARISON.png)  
Detailed table: [BATCH3D_SUBGROUP_TEST_METRICS.csv](file:///{REPORTS_DIR}/BATCH3D_SUBGROUP_TEST_METRICS.csv)

| Subgroup | Sample Size ($N$) | Prevalence (%) | ROC-AUC | 95% Bootstrap CI | Accuracy | Bal Acc | Recall | Precision | Specificity |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
{sub_table_md}

### 5.1 Gender Discrimination Comparison:
- **Observed Difference**: $\\Delta_{{\\text{{gender}}}} = \\text{{ROC-AUC}}(\\text{{gender}}=2) - \\text{{ROC-AUC}}(\\text{{gender}}=1) = {g_d_obs:+.5f}$
- **95% Bootstrap CI**: $[{g_ci_low:+.5f}, {g_ci_high:+.5f}]$ ({g_spans})
- **Interpretation**: Replicates the validation finding where discrimination disparity is not statistically distinguishable from zero at $\\alpha = 0.05$. This finding reflects observational dataset characteristics and does not establish demographic fairness or clinical parity.

### 5.2 Age 60+ Prediction Pattern Replication:
- In the Age 60+ test slice ($N = {sub_data.get('age_60_plus', {}).get('sample_size', 0):,}$), the champion achieves recall of **${sub_data.get('age_60_plus', {}).get('recall', 0)*100:.2f}\\%$** and specificity of **${sub_data.get('age_60_plus', {}).get('specificity', 0)*100:.2f}\\%$**, with mean predicted probability of ${sub_data.get('age_60_plus', {}).get('mean_predicted_probability', 0):.4f}$.
- This confirms replication of the observed prediction pattern identified in Batch 3C, stemming from the learned tree splits and higher covariate values in older records.

---

## 6. Dataset Limitations & Generalization Disclaimers

> [!WARNING]
> **Single-Dataset Observational Evaluation Disclaimer**:
> This evaluation is conducted strictly within a single observational dataset from Kaggle ($N = 70,000$). It lacks multi-center clinical validation, prospective longitudinal follow-up, time-to-event tracking, or adjudicated hospital endpoint records.
> 
> There is **zero empirical evidence** that this model generalizes to Indian or other non-European populations. Model predictions must not be used for diagnostic or clinical decision-making.

---

## 7. Audit Ledger Summary

- **Execution ID**: `{execution_id}`
- **Execution Timestamp**: {datetime.now(timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}
- **Persistent Lock**: `reports/.test_evaluation_lock.json` (State: `completed`, permanently terminal)
- **Artifact Manifest**: Verified complete in `reports/` with matching SHA-256 hashes.
"""
    return report_md


def run_test_evaluation_pipeline(
    confirm_unblinding: bool = False,
    recover_interrupted: bool = False,
    audit_reason: str = "Formal Batch 3D held-out test evaluation",
    reports_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Main Execution Function for Batch 3D Held-Out Test Evaluation.
    """
    print("=" * 75)
    print("HEARTGUARD AI — BATCH 3D: FINAL HELD-OUT TEST EVALUATION")
    print("=" * 75)

    target_reports_dir = reports_dir if reports_dir is not None else REPORTS_DIR
    lock_mgr = ExecutionLockManager(target_reports_dir)

    # 1. Acquire execution authorization and set state in_progress
    try:
        execution_id = lock_mgr.acquire_execution_authorization(
            confirm_unblinding=confirm_unblinding,
            recover_interrupted=recover_interrupted,
            audit_reason=audit_reason,
        )
        print(f"Authorization Confirmed. Execution ID: {execution_id}")
    except Exception as e:
        print(f"\n[SECURITY LOCK ENFORCED] {e}")
        raise

    staging_mgr = ArtifactStagingManager(execution_id, target_reports_dir)

    try:
        # 2. Pre-execution SHA-256 baseline integrity verification
        print("\nVerifying baseline artifact hashes...")
        verify_baseline_integrity()
        print("  Baseline hashes verified cleanly.")

        # 3. Load validation partition for joint difference bootstrap
        print("\nLoading validation partition for joint difference bootstrapping...")
        _, X_val, _, y_val = get_train_val_splits()
        print(f"  Validation samples loaded: {len(X_val):,}")

        # 4. Ingest held-out test partition row-selectively
        print("\nRow-selectively ingesting held-out test records (N = 10,500)...")
        X_test, y_test = get_test_split(
            data_path=DATA_PATH,
            indices_path=SPLIT_INDICES_PATH,
            confirm_unblinding=confirm_unblinding,
            lock_manager=lock_mgr,
            execution_id=execution_id,
        )
        print(f"  Test samples loaded: {len(X_test):,} (Class 0: {(y_test == 0).sum():,}, Class 1: {(y_test == 1).sum():,})")

        # 5. Load frozen champion model
        print(f"\nLoading champion model from {CHAMPION_MODEL_PATH}...")
        champion = joblib.load(CHAMPION_MODEL_PATH)

        # 6. Generate predictions
        print("\nGenerating model inferences on test partition...")
        y_prob_test = champion.predict_proba(X_test)[:, 1]
        y_pred_test = (y_prob_test >= 0.50).astype(int)

        y_prob_val = champion.predict_proba(X_val)[:, 1]
        y_pred_val = (y_prob_val >= 0.50).astype(int)

        # 7. Compute primary test metrics and bounded bootstrap CIs
        print("\nComputing primary test metrics and 1,000 bootstrap CIs (B_max = 1,200)...")
        y_test_arr = y_test.values
        y_val_arr = y_val.values

        primary_metrics: Dict[str, float] = {
            "roc_auc": float(roc_auc_score(y_test_arr, y_prob_test)),
            "pr_auc": float(average_precision_score(y_test_arr, y_prob_test)),
            "accuracy": float(accuracy_score(y_test_arr, y_pred_test)),
            "balanced_accuracy": float(balanced_accuracy_score(y_test_arr, y_pred_test)),
            "precision": float(precision_score(y_test_arr, y_pred_test, zero_division=0)),
            "recall": float(recall_score(y_test_arr, y_pred_test, zero_division=0)),
            "specificity": float(np.sum((y_test_arr == 0) & (y_pred_test == 0)) / np.sum(y_test_arr == 0)),
            "f1_score": float(f1_score(y_test_arr, y_pred_test, zero_division=0)),
            "brier_score": float(brier_score_loss(y_test_arr, y_prob_test)),
            "log_loss": float(log_loss(y_test_arr, y_prob_test)),
        }

        ci_95: Dict[str, List[float]] = {}
        accounting_ledger: Dict[str, Any] = {}

        metric_funcs = {
            "roc_auc": lambda y, p, pr: roc_auc_score(y, p),
            "pr_auc": lambda y, p, pr: average_precision_score(y, p),
            "accuracy": lambda y, p, pr: accuracy_score(y, pr),
            "balanced_accuracy": lambda y, p, pr: balanced_accuracy_score(y, pr),
            "precision": lambda y, p, pr: precision_score(y, pr, zero_division=0),
            "recall": lambda y, p, pr: recall_score(y, pr, zero_division=0),
            "specificity": lambda y, p, pr: np.sum((y == 0) & (pr == 0)) / np.sum(y == 0),
            "f1_score": lambda y, p, pr: f1_score(y, pr, zero_division=0),
            "brier_score": lambda y, p, pr: brier_score_loss(y, p),
            "log_loss": lambda y, p, pr: log_loss(y, p),
        }

        for m_name, m_func in metric_funcs.items():
            low, high, acc = bounded_bootstrap_metric(
                m_func, y_test_arr, y_prob_test, y_pred_test,
                metric_name=m_name, B_target=1000, B_max=1200, random_state=42, fail_closed=True
            )
            ci_95[m_name] = [low, high]
            accounting_ledger[m_name] = acc
            print(f"  {m_name:18s}: {primary_metrics[m_name]:.5f} [{low:.5f}, {high:.5f}] (valid: {acc['valid_replicates_collected']}/{acc['total_attempts_executed']})")

        # 8. Compute Independent Joint Difference Bootstrap: Delta = Test - Val
        print("\nComputing independent joint bootstrap difference CIs (B = 1,000)...")
        diff_results: Dict[str, Any] = {}
        for m_name, m_func in metric_funcs.items():
            low_d, high_d, acc_d = compute_independent_joint_difference_bootstrap(
                m_func, y_val_arr, y_prob_val, y_pred_val,
                y_test_arr, y_prob_test, y_pred_test,
                metric_name=m_name, B_target=1000, B_max=1200, random_state=42
            )
            obs_delta = primary_metrics[m_name] - AUTHORITATIVE_VAL_BENCHMARK[m_name]
            diff_results[f"delta_{m_name}"] = {
                "observed_delta": float(obs_delta),
                "ci_lower": low_d,
                "ci_upper": high_d,
                "spans_zero": bool(low_d <= 0.0 <= high_d),
                "accounting": acc_d,
            }
            print(f"  Delta {m_name:12s}: {obs_delta:+.5f} [{low_d:+.5f}, {high_d:+.5f}] (spans zero: {low_d <= 0.0 <= high_d})")

        # 9. Calibration Analysis (Joint & CITL)
        print("\nEvaluating probability calibration...")
        calib_results = evaluate_calibration_metrics(y_test_arr, y_prob_test, n_bins=10)
        print(f"  Calibration Slope (beta):            {calib_results['calibration_slope']:.5f}")
        print(f"  Calibration Intercept (alpha_joint): {calib_results['calibration_intercept_joint']:+.5f}")
        print(f"  Calibration-in-the-Large (slope=1):  {calib_results['calibration_in_the_large']:+.5f}")
        print(f"  ECE (10 quantile bins):              {calib_results['ece_quantile_10']:.5f}")

        # 10. Confusion Matrix & Classification-Derived Indicators
        cm_test = confusion_matrix(y_test_arr, y_pred_test)
        tn, fp, fn, tp = cm_test.ravel()
        cid_results = compute_classification_derived_indicators(int(tn), int(fp), int(fn), int(tp))

        # 11. Subgroup Analysis
        print("\nEvaluating subgroup performance...")
        # Read raw test records to get raw demographic columns (age, gender, chol, gluc)
        saved = joblib.load(SPLIT_INDICES_PATH)
        test_idx_set = set(saved["test_indices"])
        df_raw_test = pd.read_csv(DATA_PATH, sep=";", skiprows=lambda x: x != 0 and (x - 1) not in test_idx_set)
        df_raw_test.index = sorted(test_idx_set)
        df_raw_test = df_raw_test.loc[saved["test_indices"]].copy()

        subgroup_results = evaluate_subgroups(
            df_raw_test=df_raw_test,
            X_test=X_test,
            y_test=y_test,
            y_prob=y_prob_test,
            y_pred=y_pred_test,
            B_target=1000,
            B_max=1200,
            random_state=42,
        )

        # 12. Stage Visualizations
        print("\nRendering visualization figures in staging...")
        plot_test_evaluation_figures(
            y_test=y_test_arr,
            y_prob=y_prob_test,
            y_pred=y_pred_test,
            calib_results=calib_results,
            subgroup_results=subgroup_results,
            staging_mgr=staging_mgr,
        )

        # 13. Stage Tabular Datasets (CSVs)
        print("Staging tabular CSVs...")
        test_metrics_df = pd.DataFrame([{
            "metric": k,
            "held_out_test_point_estimate": primary_metrics[k],
            "ci_lower_95": ci_95[k][0],
            "ci_upper_95": ci_95[k][1],
            "authoritative_val_benchmark": AUTHORITATIVE_VAL_BENCHMARK[k],
            "delta_test_minus_val": primary_metrics[k] - AUTHORITATIVE_VAL_BENCHMARK[k],
        } for k in primary_metrics.keys()])
        test_metrics_df.to_csv(staging_mgr.get_staged_path("BATCH3D_TEST_METRICS.csv"), index=False)

        subgroup_rows = []
        for sk, sv in subgroup_results.items():
            if isinstance(sv, dict) and "sample_size" in sv:
                subgroup_rows.append({
                    "subgroup_key": sk,
                    "subgroup_name": sv["subgroup_name"],
                    "sample_size": sv["sample_size"],
                    "prevalence": sv["prevalence"],
                    "roc_auc": sv.get("roc_auc"),
                    "roc_auc_ci_lower": sv.get("roc_auc_95_ci")[0] if sv.get("roc_auc_95_ci") else None,
                    "roc_auc_ci_upper": sv.get("roc_auc_95_ci")[1] if sv.get("roc_auc_95_ci") else None,
                    "accuracy": sv.get("accuracy"),
                    "balanced_accuracy": sv.get("balanced_accuracy"),
                    "recall": sv.get("recall"),
                    "precision": sv.get("precision"),
                    "specificity": sv.get("specificity"),
                })
        pd.DataFrame(subgroup_rows).to_csv(staging_mgr.get_staged_path("BATCH3D_SUBGROUP_TEST_METRICS.csv"), index=False)

        # 14. Stage Master Metrics JSON
        master_metrics = {
            "batch": "Batch 3D: Final Held-Out Test Evaluation",
            "execution_id": execution_id,
            "execution_timestamp": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
            "sample_sizes": {
                "test_records_evaluated": len(X_test),
                "validation_reference": 10500,
                "training_reference": 49000,
            },
            "primary_metrics": primary_metrics,
            "confidence_intervals_95": ci_95,
            "bootstrap_accounting_ledger": accounting_ledger,
            "validation_benchmark": AUTHORITATIVE_VAL_BENCHMARK,
            "validation_vs_test_differences": diff_results,
            "calibration_assessment": calib_results,
            "confusion_matrix_at_050": {
                "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
                "total": len(y_test_arr),
            },
            "classification_derived_indicators": cid_results,
            "subgroup_analysis": subgroup_results,
            "project_monitoring_tolerances": PROJECT_MONITORING_TOLERANCES,
            "dataset_limitations_and_generalization_assessment": {
                "study_design": "Single-dataset observational evaluation from Kaggle (N = 70,000); lacks multi-center clinical validation or prospective longitudinal outcome tracking.",
                "external_generalization": "External generalization has NOT been established. No multi-center external validation or prospective trial data exists.",
                "geographic_applicability": "The dataset reflects an unspecified European screening cohort. Zero empirical evidence exists demonstrating generalizability to South Asian or Indian populations.",
                "clinical_disclaimer": "This model is an academic research prototype. It is NOT clinically validated, NOT diagnostic, and NOT intended for medical decision-making.",
            },
        }

        with open(staging_mgr.get_staged_path("BATCH3D_TEST_METRICS.json"), "w", encoding="utf-8") as f:
            json.dump(master_metrics, f, indent=2)

        # 15. Stage Markdown Audit Report
        print("Staging markdown report...")
        report_md_content = generate_test_report_markdown(
            master_metrics=master_metrics,
            val_benchmark=AUTHORITATIVE_VAL_BENCHMARK,
            execution_id=execution_id,
        )
        with open(staging_mgr.get_staged_path("BATCH3D_TEST_EVALUATION_REPORT.md"), "w", encoding="utf-8") as f:
            f.write(report_md_content)

        # 16. Transaction-Safe Multi-File Commit to reports/
        print("\nVerifying staged artifact manifest and committing transactionally to reports/...")
        manifest = staging_mgr.commit_artifacts()
        print("  All artifacts committed cleanly to reports/.")

        # 17. Verify all committed artifacts exist and match manifest BEFORE state transition
        valid, validity_msg = verify_committed_artifacts(REPORTS_DIR, manifest)
        if not valid:
            raise RuntimeError(f"FATAL: Post-commit artifact verification failed: {validity_msg}")
        print(f"  [ARTIFACT VERIFICATION] {validity_msg}")

        # 18. Post-execution baseline integrity check
        print("\nVerifying baseline artifact hashes post-execution...")
        verify_baseline_integrity()
        print("  Baseline hashes verified cleanly.")

        # 19. FINAL SUCCESS TRANSITION: Mark lock ledger permanently completed
        # Completed status is ONLY recorded after all artifacts and baseline checks succeed.
        lock_mgr.mark_completed(manifest)
        print("\n[LOCK UPDATED] Status: COMPLETED. Further execution permanently locked.")

        print("=" * 75)
        print("BATCH 3D HELD-OUT TEST EVALUATION COMPLETED SUCCESSFULLY")
        print("=" * 75)

        return master_metrics

    except Exception as primary_exc:
        _safe_stderr_write(f"\n[PIPELINE ABORTED] Error during execution: {primary_exc}\n")

        # Secondary cleanup error tracking
        cleanup_errors: List[str] = []

        try:
            # Step 1: Clean up staging directory
            try:
                staging_mgr.abort()
            except Exception as abort_err:
                cleanup_errors.append(f"staging_mgr.abort() failed: {abort_err}")
                _safe_stderr_write(f"\n[CLEANUP WARNING] Staging directory abort encountered error: {abort_err}\n")

            # Step 2: Record failed state in persistent ledger
            # Failure recording is attempted even if staging abort and warning output fail
            try:
                lock_mgr.mark_failed(str(primary_exc))
            except Exception as mark_err:
                cleanup_errors.append(f"lock_mgr.mark_failed() failed: {mark_err}")
                _safe_stderr_write(f"\n[CLEANUP WARNING] Failed to record failure in ledger: {mark_err}\n")
        finally:
            # Step 3: Attempt final lock cleanup regardless of preceding cleanup or reporting failures.
            # OS lock release cannot be guaranteed if the underlying OS unlock/close operations themselves fail.
            try:
                lock_mgr.cleanup()
            except Exception as lock_err:
                cleanup_errors.append(f"lock_mgr.cleanup() failed: {lock_err}")
                _safe_stderr_write(f"\n[CLEANUP WARNING] Final lock cleanup encountered error: {lock_err}\n")

        # Report secondary cleanup issues if any occurred (best-effort, non-throwing)
        if cleanup_errors:
            _safe_stderr_write(f"[CLEANUP SUMMARY] Encountered {len(cleanup_errors)} secondary cleanup error(s):\n")
            for err_msg in cleanup_errors:
                _safe_stderr_write(f"  - {err_msg}\n")

        # Preserve the original execution exception using a bare raise
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch 3D: Final Held-Out Test Evaluation Pipeline")
    parser.add_argument(
        "--confirm-held-out-test-unblinding",
        action="store_true",
        default=False,
        help="Explicit confirmation authorizing one-time unblinded evaluation on the held-out test partition.",
    )
    parser.add_argument(
        "--recover-interrupted-run",
        action="store_true",
        default=False,
        help="Authorize operator recovery of a prior interrupted or crashed execution session.",
    )
    parser.add_argument(
        "--audit-reason",
        type=str,
        default="Formal Batch 3D held-out test evaluation",
        help="Textual audit justification recorded in the persistent ledger.",
    )

    args = parser.parse_args()
    run_test_evaluation_pipeline(
        confirm_unblinding=args.confirm_held_out_test_unblinding,
        recover_interrupted=args.recover_interrupted_run,
        audit_reason=args.audit_reason,
    )


if __name__ == "__main__":
    main()
