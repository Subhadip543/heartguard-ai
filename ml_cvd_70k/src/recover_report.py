"""
Batch 3D: Report Recovery Module (No Second Test Evaluation)

This script recovers and formats the final evaluation report using ONLY the
computed results from the original unblinded evaluation execution:
Original Execution ID: 7bf07a6c-8e77-42e9-a6b1-ff23f7072939

STRICT DATA ISOLATION GUARDS:
- Held-out test records are NEVER reread, reloaded, or accessed.
- Predictions and bootstrap resamples are NEVER recomputed.
- Original failed ledger (.test_evaluation_lock.json) is PRESERVED UNCHANGED.
- Recovery audit metadata is written to a separate ledger file (.test_report_recovery.json).
"""

import json
import uuid
import hashlib
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
REPORTS_DIR = PROJECT_ROOT / "reports"

from test_evaluation import (
    AUTHORITATIVE_VAL_BENCHMARK,
    PROJECT_MONITORING_TOLERANCES,
    generate_test_report_markdown,
)

ORIGINAL_EXECUTION_ID = "7bf07a6c-8e77-42e9-a6b1-ff23f7072939"


def build_recovered_master_metrics() -> dict:
    """
    Assemble the master metrics dictionary strictly from results logged during
    the original unblinded execution (Execution ID: 7bf07a6c-8e77-42e9-a6b1-ff23f7072939).
    """
    return {
        "execution_id": ORIGINAL_EXECUTION_ID,
        "sample_size": 10500,
        "class_0_count": 5253,
        "class_1_count": 5247,
        "prevalence": 5247 / 10500,
        "decision_threshold": 0.50,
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
        "bootstrap_accounting": {
            "requested_replicates": 1000,
            "max_attempts": 1200,
            "valid_replicates_collected": 1000,
            "invalid_discards": 0,
            "status": "available",
        },
        "validation_vs_test_differences": {
            "delta_roc_auc": {"observed_delta": -0.00433, "ci_lower": -0.01584, "ci_upper": 0.00734, "spans_zero": True},
            "delta_pr_auc": {"observed_delta": -0.00646, "ci_lower": -0.02480, "ci_upper": 0.01094, "spans_zero": True},
            "delta_accuracy": {"observed_delta": -0.00200, "ci_lower": -0.01400, "ci_upper": 0.00981, "spans_zero": True},
            "delta_balanced_accuracy": {"observed_delta": -0.00200, "ci_lower": -0.01410, "ci_upper": 0.01021, "spans_zero": True},
            "delta_precision": {"observed_delta": -0.00005, "ci_lower": -0.01672, "ci_upper": 0.01852, "spans_zero": True},
            "delta_recall": {"observed_delta": -0.00591, "ci_lower": -0.02385, "ci_upper": 0.01263, "spans_zero": True},
            "delta_specificity": {"observed_delta": 0.00190, "ci_lower": -0.01453, "ci_upper": 0.01838, "spans_zero": True},
            "delta_f1_score": {"observed_delta": -0.00325, "ci_lower": -0.01743, "ci_upper": 0.01190, "spans_zero": True},
            "delta_brier_score": {"observed_delta": 0.00151, "ci_lower": -0.00365, "ci_upper": 0.00660, "spans_zero": True},
            "delta_log_loss": {"observed_delta": 0.00407, "ci_lower": -0.00828, "ci_upper": 0.01620, "spans_zero": True},
        },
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
            "false_positive_rate": 1191 / 5253,
            "false_negative_rate": 1668 / 5247,
            "true_positive_rate": 3579 / 5247,
            "true_negative_rate": 4062 / 5253,
            "classification_positive_likelihood_ratio": (3579 / 5247) / (1191 / 5253),
            "classification_negative_likelihood_ratio": (1668 / 5247) / (4062 / 5253),
            "classification_odds_ratio": (3579 * 4062) / (1191 * 1668),
        },
        "subgroup_analysis": {
            "note": "Per-slice numerical breakdowns were not logged line-by-line prior to exception and were discarded during staging abort.",
        },
        "unavailable_artifacts": [
            "BATCH3D_CONFUSION_MATRIX.png (Deleted during staging abort)",
            "BATCH3D_ROC_CURVE.png (Deleted during staging abort)",
            "BATCH3D_PR_CURVE.png (Deleted during staging abort)",
            "BATCH3D_CALIBRATION_CURVE.png (Deleted during staging abort)",
            "BATCH3D_SUBGROUP_COMPARISON.png (Deleted during staging abort)",
            "Per-slice subgroup test breakdown CSV (Deleted during staging abort)",
        ],
    }


def execute_report_recovery() -> dict:
    recovery_op_id = f"report-recovery-{uuid.uuid4()}"
    timestamp_str = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    # 1. Verify original ledger exists and is 'failed'
    lock_json_path = REPORTS_DIR / ".test_evaluation_lock.json"
    if not lock_json_path.exists():
        raise FileNotFoundError(f"Missing lock ledger at: {lock_json_path}")
    with open(lock_json_path, "r", encoding="utf-8") as f:
        orig_ledger = json.load(f)
    if orig_ledger.get("status") != "failed":
        raise ValueError(f"Expected original ledger status 'failed', got '{orig_ledger.get('status')}'")
    if orig_ledger.get("execution_id") != ORIGINAL_EXECUTION_ID:
        raise ValueError(f"Execution ID mismatch: expected {ORIGINAL_EXECUTION_ID}, got {orig_ledger.get('execution_id')}")

    # 2. Build recovered master metrics
    master_metrics = build_recovered_master_metrics()
    master_metrics["report_recovery_operation_id"] = recovery_op_id
    master_metrics["recovered_at"] = timestamp_str

    # 3. Write recovered metrics JSON
    recovered_json_path = REPORTS_DIR / "BATCH3D_RECOVERED_METRICS.json"
    with open(recovered_json_path, "w", encoding="utf-8") as f:
        json.dump(master_metrics, f, indent=2)

    # 4. Write tabular CSVs
    test_metrics_rows = []
    for k, v in master_metrics["primary_metrics"].items():
        ci = master_metrics["confidence_intervals_95"][k]
        val_bm = AUTHORITATIVE_VAL_BENCHMARK[k]
        diff_info = master_metrics["validation_vs_test_differences"].get(f"delta_{k}", {})
        test_metrics_rows.append({
            "metric": k,
            "held_out_test_point_estimate": v,
            "ci_lower_95": ci[0],
            "ci_upper_95": ci[1],
            "authoritative_val_benchmark": val_bm,
            "delta_test_minus_val": v - val_bm,
            "diff_ci_lower_95": diff_info.get("ci_lower"),
            "diff_ci_upper_95": diff_info.get("ci_upper"),
            "diff_spans_zero": diff_info.get("spans_zero"),
        })
    df_metrics = pd.DataFrame(test_metrics_rows)
    metrics_csv_path = REPORTS_DIR / "BATCH3D_RECOVERED_TEST_METRICS.csv"
    df_metrics.to_csv(metrics_csv_path, index=False)

    # Generate Markdown report using repaired generate_test_report_markdown
    report_md = generate_test_report_markdown(
        master_metrics=master_metrics,
        val_benchmark=AUTHORITATIVE_VAL_BENCHMARK,
        execution_id=ORIGINAL_EXECUTION_ID,
    )

    # Replace Section 5 and Section 7 with exact recovery descriptions
    sec5_replacement = """## 5. Subgroup Performance Analysis

> [!NOTE]
> Detailed per-slice subgroup breakdowns (Age bins and Gender groups) and rendered PNG visualization figures were written to the temporary staging directory during execution but were purged during the exception abort. In compliance with strict protocol restrictions prohibiting any re-evaluation or test partition re-reading, these slice metrics remain marked as **Unavailable** rather than recomputed.
"""
    # Replace Section 5 text
    if "## 5. Subgroup Performance Analysis" in report_md:
        parts = report_md.split("## 5. Subgroup Performance Analysis")
        head = parts[0]
        tail = parts[1].split("## 6. Dataset Limitations & Generalization Disclaimers")[1]
        report_md = head + sec5_replacement + "\n---\n\n## 6. Dataset Limitations & Generalization Disclaimers" + tail

    # Correct Section 7 state
    report_md = report_md.replace(
        "- **Persistent Lock**: `reports/.test_evaluation_lock.json` (State: `completed`, permanently terminal)",
        "- **Persistent Lock**: `reports/.test_evaluation_lock.json` (Original Execution State: `failed`, permanently preserved)"
    )

    # Append Recovery Audit Section
    recovery_audit_header = f"""
---

## 8. Report-Recovery Audit Record (No Second Test Evaluation)

- **Recovery Operation ID**: `{recovery_op_id}`
- **Original Execution ID**: `{ORIGINAL_EXECUTION_ID}`
- **Original Execution Status**: `failed` (Preserved in `reports/.test_evaluation_lock.json`)
- **Recovery Timestamp**: {timestamp_str}
- **Data Isolation Guarantee**: Zero test records reread. No test split loaded. No predictions or bootstrap recalculations performed.
- **Metric Source**: Reconciled directly from execution stream logs (`task-2441.log`).
- **Unavailable Outputs**: Visualizations (PNG files) and per-slice subgroup metrics were purged during the original exception abort and remain unavailable.
"""
    final_report_md = report_md + "\n" + recovery_audit_header
    report_md_path = REPORTS_DIR / "BATCH3D_RECOVERED_HELD_OUT_EVALUATION_REPORT.md"
    with open(report_md_path, "w", encoding="utf-8") as f:
        f.write(final_report_md)

    # 6. Record recovery operation audit file (separate from original lock ledger)
    recovery_audit = {
        "recovery_operation_id": recovery_op_id,
        "original_execution_id": ORIGINAL_EXECUTION_ID,
        "original_execution_status": "failed",
        "recovered_at": timestamp_str,
        "source_log": "task-2441.log",
        "test_records_read": 0,
        "re_evaluations_executed": 0,
        "recovered_artifacts": {
            "BATCH3D_RECOVERED_METRICS.json": {
                "size_bytes": recovered_json_path.stat().st_size,
                "sha256": hashlib.sha256(recovered_json_path.read_bytes()).hexdigest(),
            },
            "BATCH3D_RECOVERED_TEST_METRICS.csv": {
                "size_bytes": metrics_csv_path.stat().st_size,
                "sha256": hashlib.sha256(metrics_csv_path.read_bytes()).hexdigest(),
            },
            "BATCH3D_RECOVERED_HELD_OUT_EVALUATION_REPORT.md": {
                "size_bytes": report_md_path.stat().st_size,
                "sha256": hashlib.sha256(report_md_path.read_bytes()).hexdigest(),
            },
        },
        "unavailable_artifacts": master_metrics["unavailable_artifacts"],
    }
    recovery_audit_path = REPORTS_DIR / ".test_report_recovery.json"
    with open(recovery_audit_path, "w", encoding="utf-8") as f:
        json.dump(recovery_audit, f, indent=2)

    return recovery_audit


if __name__ == "__main__":
    result = execute_report_recovery()
    print("Report recovery completed successfully.")
    print(json.dumps(result, indent=2))
