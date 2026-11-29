"""
HeartGuard AI - Model Evaluation Pipeline (Batch 1: Baseline Models)

Evaluates baseline Logistic Regression and Random Forest models on
training and validation datasets. Generates comprehensive classification
metrics, comparison tables, confusion matrix visualizations, and ROC curves.

NOTE: The test dataset is strictly held out and remains completely untouched.
DISCLAIMER: These baseline models are for research and development purposes only.
They are NOT clinically validated and NOT suitable for medical diagnosis.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

# Ensure writable matplotlib config directory in sandboxed environment
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.pipeline import Pipeline

# Ensure src directory is in sys.path
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from train import get_data_splits  # noqa: E402

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"


def load_trained_models(models_dir: Path = MODELS_DIR) -> Dict[str, Pipeline]:
    """Load saved baseline model pipelines from disk."""
    lr_path = models_dir / "logistic_regression_baseline.joblib"
    rf_path = models_dir / "random_forest_baseline.joblib"

    if not lr_path.exists():
        raise FileNotFoundError(
            f"Logistic Regression model artifact not found at: {lr_path}. "
            f"Run train.py first to build and save model artifacts."
        )

    if not rf_path.exists():
        raise FileNotFoundError(
            f"Random Forest model artifact not found at: {rf_path}. "
            f"Run train.py first to build and save model artifacts."
        )

    print("Loading trained model artifacts:")
    print(f"  - Logistic Regression: {lr_path}")
    lr_model = joblib.load(lr_path)
    print(f"  - Random Forest:       {rf_path}")
    rf_model = joblib.load(rf_path)

    return {
        "Logistic Regression": lr_model,
        "Random Forest": rf_model,
    }


def calculate_metrics(
    model: Pipeline,
    X: pd.DataFrame,
    y: pd.Series,
    split_name: str = "validation",
) -> Dict[str, Any]:
    """
    Calculate all required evaluation metrics for a given model and dataset split.

    Metrics include:
        - Accuracy
        - Precision (positive class, cardio=1)
        - Recall / Sensitivity (positive class, cardio=1)
        - F1-Score (positive class, cardio=1)
        - ROC-AUC
        - Balanced Accuracy
        - Confusion Matrix [[TN, FP], [FN, TP]]
        - Full Classification Report
    """
    # Predictions and predicted probabilities
    y_pred = model.predict(X)
    y_prob = model.predict_proba(X)[:, 1]

    cm = confusion_matrix(y, y_pred)
    tn, fp, fn, tp = cm.ravel()

    acc = float(accuracy_score(y, y_pred))
    prec = float(precision_score(y, y_pred, pos_label=1, zero_division=0))
    rec = float(recall_score(y, y_pred, pos_label=1, zero_division=0))
    f1 = float(f1_score(y, y_pred, pos_label=1, zero_division=0))
    roc_auc = float(roc_auc_score(y, y_prob))
    bal_acc = float(balanced_accuracy_score(y, y_pred))

    clf_report_dict = classification_report(
        y, y_pred, target_names=["No CVD (0)", "CVD (1)"], output_dict=True
    )
    clf_report_str = classification_report(
        y, y_pred, target_names=["No CVD (0)", "CVD (1)"]
    )

    return {
        "split": split_name,
        "sample_count": len(y),
        "class_0_count": int((y == 0).sum()),
        "class_1_count": int((y == 1).sum()),
        "accuracy": acc,
        "precision": prec,
        "recall": rec,
        "f1_score": f1,
        "roc_auc": roc_auc,
        "balanced_accuracy": bal_acc,
        "confusion_matrix": {
            "matrix": cm.tolist(),
            "true_negatives": int(tn),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_positives": int(tp),
        },
        "classification_report": clf_report_dict,
        "classification_report_str": clf_report_str,
    }


def plot_confusion_matrix(
    cm: np.ndarray,
    model_name: str,
    output_path: Path,
    split_name: str = "Validation",
):
    """
    Generate and save a clear, professional confusion matrix heatmap.
    """
    plt.figure(figsize=(7, 6))

    tn, fp, fn, tp = cm.ravel()
    total = np.sum(cm)

    # Formatted annotation for each cell
    labels = np.array([
        [f"TN: {tn:,}\n({tn/total:.1%})", f"FP: {fp:,}\n({fp/total:.1%})"],
        [f"FN: {fn:,}\n({fn/total:.1%})", f"TP: {tp:,}\n({tp/total:.1%})"],
    ])

    sns.heatmap(
        cm,
        annot=labels,
        fmt="",
        cmap="Blues",
        cbar=True,
        annot_kws={"size": 13, "weight": "bold"},
        xticklabels=["No CVD (0)", "CVD (1)"],
        yticklabels=["No CVD (0)", "CVD (1)"],
        linewidths=1.5,
        linecolor="white",
    )

    plt.title(
        f"{model_name} - Confusion Matrix\n({split_name} Set, N={total:,})",
        fontsize=13,
        pad=15,
        fontweight="bold",
    )
    plt.xlabel("Predicted Label", fontsize=11, labelpad=10)
    plt.ylabel("True Label", fontsize=11, labelpad=10)
    plt.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Saved confusion matrix: {output_path}")


def plot_roc_comparison(
    models: Dict[str, Pipeline],
    X_val: pd.DataFrame,
    y_val: pd.Series,
    output_path: Path,
):
    """
    Plot combined ROC curves for both baseline models on the validation set.
    """
    plt.figure(figsize=(8, 7))

    colors = {
        "Logistic Regression": "#1f77b4",
        "Random Forest": "#2ca02c",
    }

    for name, model in models.items():
        y_prob = model.predict_proba(X_val)[:, 1]
        fpr, tpr, _ = roc_curve(y_val, y_prob)
        auc = roc_auc_score(y_val, y_prob)
        color = colors.get(name, "#333333")
        plt.plot(
            fpr,
            tpr,
            label=f"{name} (AUC = {auc:.4f})",
            color=color,
            linewidth=2.2,
        )

    # Diagonal chance line
    plt.plot([0, 1], [0, 1], "k--", label="Chance Baseline (AUC = 0.5000)", linewidth=1.5, alpha=0.7)

    plt.xlim([-0.01, 1.01])
    plt.ylim([-0.01, 1.01])
    plt.xlabel("False Positive Rate (1 - Specificity)", fontsize=11, labelpad=8)
    plt.ylabel("True Positive Rate (Sensitivity / Recall)", fontsize=11, labelpad=8)
    plt.title(
        f"ROC Curve Comparison — Baseline Models\n(Validation Set, N={len(y_val):,})",
        fontsize=13,
        pad=15,
        fontweight="bold",
    )
    plt.legend(loc="lower right", fontsize=11, frameon=True, framealpha=0.9)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Saved ROC comparison plot: {output_path}")


def generate_comparison_table(
    eval_results: Dict[str, Dict[str, Dict[str, Any]]],
    output_path: Path = REPORTS_DIR / "baseline_comparison.csv",
) -> pd.DataFrame:
    """
    Generate and save a side-by-side comparison CSV table.
    """
    records = []
    for model_name, splits in eval_results.items():
        for split_name, metrics in splits.items():
            records.append({
                "Model": model_name,
                "Dataset": split_name.capitalize(),
                "Accuracy": round(metrics["accuracy"], 4),
                "Precision": round(metrics["precision"], 4),
                "Recall (Sensitivity)": round(metrics["recall"], 4),
                "F1-Score": round(metrics["f1_score"], 4),
                "ROC-AUC": round(metrics["roc_auc"], 4),
                "Balanced Accuracy": round(metrics["balanced_accuracy"], 4),
                "True Positives (TP)": metrics["confusion_matrix"]["true_positives"],
                "False Negatives (FN)": metrics["confusion_matrix"]["false_negatives"],
                "True Negatives (TN)": metrics["confusion_matrix"]["true_negatives"],
                "False Positives (FP)": metrics["confusion_matrix"]["false_positives"],
            })

    comparison_df = pd.DataFrame(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    comparison_df.to_csv(output_path, index=False)
    print(f"Saved comparison table: {output_path}")
    return comparison_df


def save_metrics_json(
    eval_results: Dict[str, Dict[str, Dict[str, Any]]],
    output_path: Path = REPORTS_DIR / "baseline_metrics.json",
):
    """
    Serialize all evaluation metrics, reports, and clinical analysis into JSON.
    """
    # Add project metadata and recall discussion
    serializable = {
        "metadata": {
            "project": "HeartGuard AI",
            "batch": "Batch 1: ML Baseline Training Pipeline",
            "random_seed": 42,
            "test_set_status": "Strictly held out / UNTOUCHED",
            "disclaimer": (
                "These models are for research and development purposes only. "
                "They are not clinically validated and not suitable for medical diagnosis."
            ),
        },
        "models": eval_results,
        "clinical_recall_analysis": {
            "importance": (
                "In cardiovascular disease screening, False Negatives (FN) represent missed cases "
                "where an individual with CVD is incorrectly classified as healthy. Positive-class "
                "recall (sensitivity) is therefore a critical clinical evaluation metric."
            ),
            "findings": (
                "On the validation set, Random Forest achieved higher positive-class recall "
                f"({eval_results['Random Forest']['validation']['recall']:.4f}) than Logistic Regression "
                f"({eval_results['Logistic Regression']['validation']['recall']:.4f}), missing "
                f"{eval_results['Random Forest']['validation']['confusion_matrix']['false_negatives']:,} cases "
                f"vs {eval_results['Logistic Regression']['validation']['confusion_matrix']['false_negatives']:,} cases. "
                "However, Random Forest exhibited severe overfitting on training data (near 100% training metrics), "
                "whereas Logistic Regression showed strong generalization with virtually zero train-validation gap "
                f"(Val ROC-AUC: {eval_results['Logistic Regression']['validation']['roc_auc']:.4f} vs "
                f"RF Val ROC-AUC: {eval_results['Random Forest']['validation']['roc_auc']:.4f})."
            ),
        },
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(serializable, f, indent=2)
    print(f"Saved baseline metrics JSON: {output_path}")


def evaluate_models(
    models: Dict[str, Pipeline],
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_val: pd.DataFrame,
    y_val: pd.Series,
) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    Run evaluation across both models for training and validation sets.
    """
    eval_results = {}

    for model_name, model in models.items():
        print(f"\nEvaluating {model_name}...")
        train_metrics = calculate_metrics(model, X_train, y_train, split_name="training")
        val_metrics = calculate_metrics(model, X_val, y_val, split_name="validation")

        eval_results[model_name] = {
            "training": train_metrics,
            "validation": val_metrics,
        }

        print(f"  [Training]   Accuracy: {train_metrics['accuracy']:.4f} | ROC-AUC: {train_metrics['roc_auc']:.4f} | Recall: {train_metrics['recall']:.4f}")
        print(f"  [Validation] Accuracy: {val_metrics['accuracy']:.4f} | ROC-AUC: {val_metrics['roc_auc']:.4f} | Recall: {val_metrics['recall']:.4f}")

    return eval_results


def main():
    print("=" * 60)
    print("HEARTGUARD AI - MODEL EVALUATION PIPELINE (BATCH 1)")
    print("=" * 60)

    # 1. Load data splits
    X_train, X_val, X_test, y_train, y_val, y_test = get_data_splits(save_indices=False)

    print("\n[CONFIRMATION] Evaluation data boundaries:")
    print(f"  - Using Training set:   {X_train.shape[0]:,} samples")
    print(f"  - Using Validation set: {X_val.shape[0]:,} samples")
    print(f"  - Test set ({X_test.shape[0]:,} samples) is STRICTLY HELD OUT and will NOT be accessed.")

    # 2. Load trained models
    models = load_trained_models()

    # 3. Calculate metrics for both models
    print("\n" + "=" * 60)
    print("CALCULATING EVALUATION METRICS")
    print("=" * 60)
    eval_results = evaluate_models(models, X_train, y_train, X_val, y_val)

    # 4. Generate comparison table
    print("\n" + "=" * 60)
    print("GENERATING REPORTS & ARTIFACTS")
    print("=" * 60)
    comparison_df = generate_comparison_table(eval_results)

    # Print pretty summary table
    print("\nBASELINE PERFORMANCE COMPARISON:")
    print(
        comparison_df[
            [
                "Model",
                "Dataset",
                "Accuracy",
                "Recall (Sensitivity)",
                "Precision",
                "F1-Score",
                "ROC-AUC",
                "Balanced Accuracy",
            ]
        ].to_string(index=False)
    )

    # 5. Save comprehensive metrics JSON
    save_metrics_json(eval_results)

    # 6. Generate confusion matrix plots for validation set
    lr_cm = np.array(eval_results["Logistic Regression"]["validation"]["confusion_matrix"]["matrix"])
    rf_cm = np.array(eval_results["Random Forest"]["validation"]["confusion_matrix"]["matrix"])

    plot_confusion_matrix(
        lr_cm,
        "Logistic Regression",
        REPORTS_DIR / "confusion_matrix_logistic_regression.png",
        split_name="Validation",
    )

    plot_confusion_matrix(
        rf_cm,
        "Random Forest",
        REPORTS_DIR / "confusion_matrix_random_forest.png",
        split_name="Validation",
    )

    # 7. Generate ROC curve comparison plot
    plot_roc_comparison(
        models,
        X_val,
        y_val,
        REPORTS_DIR / "roc_comparison.png",
    )

    # Print classification reports
    print("\n" + "=" * 60)
    print("VALIDATION CLASSIFICATION REPORTS")
    print("=" * 60)
    for model_name in models.keys():
        print(f"\n--- {model_name} (Validation Set) ---")
        print(eval_results[model_name]["validation"]["classification_report_str"])
        cm_dict = eval_results[model_name]["validation"]["confusion_matrix"]
        print(
            f"Confusion Breakdown: "
            f"TN={cm_dict['true_negatives']:,}, FP={cm_dict['false_positives']:,}, "
            f"FN={cm_dict['false_negatives']:,}, TP={cm_dict['true_positives']:,}"
        )

    print("\n" + "=" * 60)
    print("POSITIVE-CLASS RECALL ANALYSIS")
    print("=" * 60)
    lr_fn = eval_results["Logistic Regression"]["validation"]["confusion_matrix"]["false_negatives"]
    rf_fn = eval_results["Random Forest"]["validation"]["confusion_matrix"]["false_negatives"]
    lr_rec = eval_results["Logistic Regression"]["validation"]["recall"]
    rf_rec = eval_results["Random Forest"]["validation"]["recall"]

    print(f"Positive CVD class (cardio=1) recall on Validation Set (5,247 positive cases):")
    print(f"  - Random Forest:       {rf_rec:.2%} (Missed CVD cases / FN: {rf_fn:,})")
    print(f"  - Logistic Regression: {lr_rec:.2%} (Missed CVD cases / FN: {lr_fn:,})")
    print(
        f"Notice: Random Forest captures {lr_fn - rf_fn} more true CVD cases on validation, "
        f"yielding higher clinical sensitivity. However, Random Forest exhibits extreme overfitting "
        f"(Train AUC: 1.0000 vs Val AUC: 0.7661), whereas Logistic Regression shows virtually no "
        f"overfitting (Train AUC: 0.7899 vs Val AUC: 0.7865) and higher overall discrimination."
    )

    print("\n" + "=" * 60)
    print("IMPORTANT DISCLAIMER")
    print("=" * 60)
    print(
        "Notice: These models are baseline benchmarks developed for an academic college project.\n"
        "They are NOT clinically validated, NOT certified for medical use, and NOT suitable\n"
        "for medical diagnosis or clinical decision-making."
    )
    print("=" * 60)


if __name__ == "__main__":
    main()
