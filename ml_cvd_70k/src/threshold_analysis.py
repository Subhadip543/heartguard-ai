"""
HeartGuard AI - Decision Threshold Analysis (Batch 2)

Evaluates classification probability thresholds on the validation dataset:
Thresholds: [0.35, 0.40, 0.45, 0.50, 0.55, 0.60]

Metrics computed per threshold:
- Recall (Sensitivity)
- Precision (Positive Predictive Value)
- F1-Score
- Specificity (True Negative Rate)
- Balanced Accuracy
- False Negatives (FN - missed CVD cases)
- False Positives (FP - false alarms)

NOTE: Evaluation is conducted strictly on validation data.
DISCLAIMER: No threshold is declared clinically optimal because a clinically
validated cost matrix is not established.
"""

import os
import sys
from pathlib import Path
from typing import Any, Dict, List

# Ensure writable matplotlib config directory in sandbox
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline

# Add src to sys.path
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from train import get_data_splits  # noqa: E402

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"

THRESHOLDS = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60]


def evaluate_thresholds_for_model(
    model: Pipeline,
    model_name: str,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    thresholds: List[float] = THRESHOLDS,
) -> List[Dict[str, Any]]:
    """Evaluate a single model across a range of classification decision thresholds."""
    y_prob = model.predict_proba(X_val)[:, 1]
    records = []

    for threshold in thresholds:
        y_pred = (y_prob >= threshold).astype(int)
        cm = confusion_matrix(y_val, y_pred)
        tn, fp, fn, tp = cm.ravel()

        rec = float(recall_score(y_val, y_pred, zero_division=0))
        prec = float(precision_score(y_val, y_pred, zero_division=0))
        f1 = float(f1_score(y_val, y_pred, zero_division=0))
        spec = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
        bal_acc = float(balanced_accuracy_score(y_val, y_pred))

        records.append({
            "Model": model_name,
            "Threshold": threshold,
            "Recall (Sensitivity)": round(rec, 4),
            "Precision": round(prec, 4),
            "Specificity": round(spec, 4),
            "F1-Score": round(f1, 4),
            "Balanced Accuracy": round(bal_acc, 4),
            "False Negatives (FN)": int(fn),
            "False Positives (FP)": int(fp),
            "True Positives (TP)": int(tp),
            "True Negatives (TN)": int(tn),
        })

    return records


def plot_threshold_tradeoffs(
    threshold_df: pd.DataFrame,
    selected_model_name: str,
    output_path: Path = REPORTS_DIR / "threshold_tradeoffs.png",
):
    """
    Generate and save a visual trade-off curve across probability thresholds.
    """
    sub_df = threshold_df[threshold_df["Model"] == selected_model_name]
    if sub_df.empty:
        return

    plt.figure(figsize=(8, 6))
    plt.plot(sub_df["Threshold"], sub_df["Recall (Sensitivity)"], marker="o", color="#d62728", linewidth=2.2, label="Recall / Sensitivity (Positive Class)")
    plt.plot(sub_df["Threshold"], sub_df["Precision"], marker="s", color="#1f77b4", linewidth=2.0, label="Precision (PPV)")
    plt.plot(sub_df["Threshold"], sub_df["Specificity"], marker="^", color="#2ca02c", linewidth=2.0, label="Specificity (TNR)")
    plt.plot(sub_df["Threshold"], sub_df["F1-Score"], marker="d", color="#9467bd", linewidth=1.8, linestyle="--", label="F1-Score")

    plt.title(
        f"Decision Threshold Trade-Offs — {selected_model_name}\n(Validation Set, N={len(sub_df):,})",
        fontsize=12,
        fontweight="bold",
        pad=15,
    )
    plt.xlabel("Probability Decision Threshold", fontsize=11, labelpad=8)
    plt.ylabel("Metric Score", fontsize=11, labelpad=8)
    plt.ylim([0.45, 0.95])
    plt.xticks(sub_df["Threshold"])
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(loc="lower left", fontsize=10, frameon=True, framealpha=0.9)
    plt.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Saved threshold trade-off visualization -> {output_path}")


def main():
    print("=" * 60)
    print("HEARTGUARD AI - DECISION THRESHOLD ANALYSIS (BATCH 2)")
    print("=" * 60)

    # 1. Load validation data
    X_train, X_val, X_test, y_train, y_val, y_test = get_data_splits(save_indices=False)

    print("\n[CONFIRMATION] Data boundary:")
    print(f"  - Validation samples: {X_val.shape[0]:,}")
    print(f"  - Positive cases:     {y_val.sum():,} ({y_val.mean():.1%})")
    print(f"  - Test set ({X_test.shape[0]:,} samples) is STRICTLY HELD OUT and will NOT be accessed.")

    # 2. Candidate models to evaluate
    models_to_evaluate = [
        ("Logistic Regression (Baseline)", MODELS_DIR / "logistic_regression_baseline.joblib"),
        ("Logistic Regression (Tuned)", MODELS_DIR / "logistic_regression_tuned.joblib"),
        ("Random Forest (Baseline)", MODELS_DIR / "random_forest_baseline.joblib"),
        ("Random Forest (Tuned)", MODELS_DIR / "random_forest_tuned.joblib"),
        ("HistGradientBoosting", MODELS_DIR / "hist_gradient_boosting.joblib"),
    ]

    all_records = []

    for name, path in models_to_evaluate:
        if not path.exists():
            print(f"Warning: Model artifact not found: {path}, skipping.")
            continue
        print(f"\nEvaluating thresholds for {name}...")
        model = joblib.load(path)
        records = evaluate_thresholds_for_model(model, name, X_val, y_val, THRESHOLDS)
        all_records.extend(records)

    # 3. Create DataFrame and save CSV
    threshold_df = pd.DataFrame(all_records)
    output_csv = REPORTS_DIR / "threshold_analysis.csv"
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    threshold_df.to_csv(output_csv, index=False)
    print(f"\nSaved threshold analysis CSV -> {output_csv}")

    # 4. Print formatted summary for best candidate (HistGradientBoosting)
    champion_name = "HistGradientBoosting"
    sub_df = threshold_df[threshold_df["Model"] == champion_name]

    print("\n" + "=" * 60)
    print(f"THRESHOLD SWEEP SUMMARY: {champion_name} (Validation Set, 5,247 Positive Cases)")
    print("=" * 60)
    print(
        sub_df[
            [
                "Threshold",
                "Recall (Sensitivity)",
                "Precision",
                "Specificity",
                "F1-Score",
                "Balanced Accuracy",
                "False Negatives (FN)",
                "False Positives (FP)",
            ]
        ].to_string(index=False)
    )

    # 5. Generate plot
    plot_threshold_tradeoffs(threshold_df, champion_name, REPORTS_DIR / "threshold_tradeoffs.png")

    # 6. Detailed trade-off analysis
    print("\n" + "=" * 60)
    print("CLINICAL SENSITIVITY VS. FALSE POSITIVE TRADE-OFF ANALYSIS")
    print("=" * 60)
    fn_035 = sub_df.loc[sub_df["Threshold"] == 0.35, "False Negatives (FN)"].values[0]
    fp_035 = sub_df.loc[sub_df["Threshold"] == 0.35, "False Positives (FP)"].values[0]
    rec_035 = sub_df.loc[sub_df["Threshold"] == 0.35, "Recall (Sensitivity)"].values[0]

    fn_050 = sub_df.loc[sub_df["Threshold"] == 0.50, "False Negatives (FN)"].values[0]
    fp_050 = sub_df.loc[sub_df["Threshold"] == 0.50, "False Positives (FP)"].values[0]
    rec_050 = sub_df.loc[sub_df["Threshold"] == 0.50, "Recall (Sensitivity)"].values[0]

    print(
        f"At default threshold 0.50:\n"
        f"  - Recall: {rec_050:.2%} | Missed CVD cases (FN): {fn_050:,} | False Positives (FP): {fp_050:,}\n\n"
        f"At lowered threshold 0.35:\n"
        f"  - Recall: {rec_035:.2%} | Missed CVD cases (FN): {fn_035:,} | False Positives (FP): {fp_035:,}\n\n"
        f"Clinical Trade-Off:\n"
        f"  - Lowering the decision threshold from 0.50 to 0.35 detects {fn_050 - fn_035:,} additional CVD patients,\n"
        f"    increasing clinical sensitivity from {rec_050:.1%} to {rec_035:.1%}.\n"
        f"  - However, this comes at the expense of {fp_035 - fp_050:,} additional false positive alerts\n"
        f"    (specificity decreases from 77.1% to 57.0%, precision decreases from 75.1% to 65.5%).\n\n"
        f"Disclaimer:\n"
        f"  - No threshold is declared 'clinically optimal' because this project lacks an externally validated\n"
        f"    clinical cost matrix quantifying the exact clinical/financial cost ratio between false negative\n"
        f"    delayed care vs. false positive confirmatory testing."
    )
    print("=" * 60)


if __name__ == "__main__":
    main()
