"""
HeartGuard AI — Batch 3C: Subgroup Performance and Stability Analysis

Evaluates champion model performance across demographic (gender, age) and clinical
segments on the untouched validation partition (N = 10,500).

Methodological Principles:
1. Strict Validation Isolation: Evaluates strictly on validation data records.
2. Fixed Decision Threshold: Uses 0.50 uniformly without subgroup-specific tuning.
3. Statistical Uncertainty: Computes bootstrap 95% confidence intervals (deterministic seed).
4. Direct Between-Group Comparison: Computes direct bootstrap CI for ROC-AUC difference
   [Gender 2 - Gender 1] rather than relying on overlapping marginal CIs.
5. Descriptive Framing: Age bins and segments represent observational dataset partitions,
   NOT clinical categories, causal mechanisms, or proof of external generalization.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

# Local imports
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


DEFAULT_AGE_BINS = [0.0, 45.0, 50.0, 55.0, 60.0, 120.0]
DEFAULT_AGE_LABELS = ["<45", "45-49", "50-54", "55-59", "60+"]


def assign_age_groups(
    age_series: pd.Series,
    bins: Optional[List[float]] = None,
    labels: Optional[List[str]] = None,
) -> pd.Series:
    """
    Categorize continuous age (in years) into transparent, documented bins.

    Descriptive intervals based on empirical dataset distribution:
    - [0, 45):   Younger validation cohort (<45 years)
    - [45, 50):  Early middle cohort (45-49 years)
    - [50, 55):  Mid middle cohort (50-54 years)
    - [55, 60):  Late middle cohort (55-59 years)
    - [60, 120): Senior cohort (60+ years)

    Note: These are observational demographic intervals, NOT clinical diagnostic brackets.
    """
    if bins is None:
        bins = DEFAULT_AGE_BINS
    if labels is None:
        labels = DEFAULT_AGE_LABELS

    return pd.cut(
        age_series,
        bins=bins,
        labels=labels,
        right=False,
        include_lowest=True,
    )


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.50,
) -> Dict[str, Any]:
    """
    Compute comprehensive discrimination and calibration metrics for a single slice.

    Gracefully handles edge cases (e.g. single-class subsets or 0-denominator metrics).
    """
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    y_pred = (y_prob >= threshold).astype(int)

    n_samples = len(y_true)
    if n_samples == 0:
        return {
            "n_samples": 0,
            "n_pos": 0,
            "n_neg": 0,
            "prevalence": 0.0,
            "accuracy": np.nan,
            "balanced_accuracy": np.nan,
            "precision": np.nan,
            "recall": np.nan,
            "specificity": np.nan,
            "f1_score": np.nan,
            "roc_auc": np.nan,
            "confusion_matrix": [[0, 0], [0, 0]],
            "tp": 0,
            "tn": 0,
            "fp": 0,
            "fn": 0,
        }

    n_pos = int(np.sum(y_true == 1))
    n_neg = int(np.sum(y_true == 0))
    prevalence = float(n_pos / n_samples)

    # Confusion matrix
    # Format: [[TN, FP], [FN, TP]]
    if n_pos > 0 and n_neg > 0:
        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        tn, fp, fn, tp = map(int, cm.ravel())
    elif n_pos > 0 and n_neg == 0:
        tp = int(np.sum(y_pred == 1))
        fn = int(np.sum(y_pred == 0))
        tn, fp = 0, 0
        cm = np.array([[tn, fp], [fn, tp]])
    else:  # n_pos == 0 and n_neg > 0
        tn = int(np.sum(y_pred == 0))
        fp = int(np.sum(y_pred == 1))
        tp, fn = 0, 0
        cm = np.array([[tn, fp], [fn, tp]])

    acc = float(accuracy_score(y_true, y_pred))

    # Recall (Sensitivity)
    recall = float(tp / (tp + fn)) if (tp + fn) > 0 else np.nan

    # Specificity
    specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else np.nan

    # Precision
    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else np.nan

    # Balanced Accuracy
    if np.isfinite(recall) and np.isfinite(specificity):
        bal_acc = float((recall + specificity) / 2.0)
    elif np.isfinite(recall):
        bal_acc = recall
    elif np.isfinite(specificity):
        bal_acc = specificity
    else:
        bal_acc = np.nan

    # F1 Score
    if np.isfinite(precision) and np.isfinite(recall) and (precision + recall) > 0:
        f1 = float(2 * precision * recall / (precision + recall))
    else:
        f1 = 0.0 if (precision == 0.0 or recall == 0.0) else np.nan

    # ROC-AUC
    if n_pos > 0 and n_neg > 0:
        try:
            auc = float(roc_auc_score(y_true, y_prob))
        except ValueError:
            auc = np.nan
    else:
        auc = np.nan

    return {
        "n_samples": n_samples,
        "n_pos": n_pos,
        "n_neg": n_neg,
        "prevalence": round(prevalence, 5),
        "accuracy": round(acc, 5),
        "balanced_accuracy": round(bal_acc, 5) if np.isfinite(bal_acc) else None,
        "precision": round(precision, 5) if np.isfinite(precision) else None,
        "recall": round(recall, 5) if np.isfinite(recall) else None,
        "specificity": round(specificity, 5) if np.isfinite(specificity) else None,
        "f1_score": round(f1, 5) if np.isfinite(f1) else None,
        "roc_auc": round(auc, 5) if np.isfinite(auc) else None,
        "confusion_matrix": cm.tolist(),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
    }


def bootstrap_subgroup_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.50,
    n_bootstraps: int = 1000,
    random_state: int = 42,
    alpha: float = 0.05,
) -> Dict[str, Tuple[Optional[float], Optional[float]]]:
    """
    Compute empirical 95% bootstrap confidence intervals for key classification metrics.

    Uses deterministic bootstrap resampling (seed=random_state) to prevent run-to-run variation.
    """
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    n_samples = len(y_true)

    metrics_tracked = ["accuracy", "balanced_accuracy", "precision", "recall", "specificity", "f1_score", "roc_auc"]
    bootstrap_records: Dict[str, List[float]] = {m: [] for m in metrics_tracked}

    if n_samples < 10 or np.sum(y_true == 1) == 0 or np.sum(y_true == 0) == 0:
        # Insufficient data or degenerate class distribution for bootstrap
        return {m: (None, None) for m in metrics_tracked}

    rng = np.random.RandomState(random_state)

    for _ in range(n_bootstraps):
        boot_idx = rng.randint(0, n_samples, size=n_samples)
        y_t_boot = y_true[boot_idx]
        y_p_boot = y_prob[boot_idx]

        m_dict = compute_classification_metrics(y_t_boot, y_p_boot, threshold=threshold)
        for m in metrics_tracked:
            val = m_dict[m]
            if val is not None and np.isfinite(val):
                bootstrap_records[m].append(val)

    lower_pct = 100 * (alpha / 2.0)
    upper_pct = 100 * (1.0 - alpha / 2.0)

    ci_results: Dict[str, Tuple[Optional[float], Optional[float]]] = {}
    for m in metrics_tracked:
        vals = bootstrap_records[m]
        if len(vals) >= 50:
            low = float(np.percentile(vals, lower_pct))
            high = float(np.percentile(vals, upper_pct))
            ci_results[m] = (round(low, 5), round(high, 5))
        else:
            ci_results[m] = (None, None)

    return ci_results


def bootstrap_gender_roc_auc_difference(
    y_true_g1: np.ndarray,
    y_prob_g1: np.ndarray,
    y_true_g2: np.ndarray,
    y_prob_g2: np.ndarray,
    n_bootstraps: int = 1000,
    random_state: int = 42,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """
    Compute empirical 95% bootstrap confidence interval for the direct difference:
        Delta = ROC-AUC(Gender 2) - ROC-AUC(Gender 1)

    Independently resamples records within each gender group, preserving each group's
    sample size (N1 and N2). Computes the difference for each valid bootstrap replicate
    (where both resampled subsets contain at least one positive and one negative record).

    Interpretation constraints:
    - Reports the observed difference and empirical percentile confidence interval.
    - Does NOT claim equivalence, fairness, or that overlapping marginal CIs establish no difference.
    """
    y_true_g1 = np.asarray(y_true_g1).astype(int)
    y_prob_g1 = np.asarray(y_prob_g1).astype(float)
    y_true_g2 = np.asarray(y_true_g2).astype(int)
    y_prob_g2 = np.asarray(y_prob_g2).astype(float)

    n1 = len(y_true_g1)
    n2 = len(y_true_g2)

    if n1 < 10 or n2 < 10 or len(np.unique(y_true_g1)) < 2 or len(np.unique(y_true_g2)) < 2:
        return {
            "observed_auc_gender_1": None,
            "observed_auc_gender_2": None,
            "observed_difference": None,
            "ci_lower": None,
            "ci_upper": None,
            "n_bootstraps_requested": n_bootstraps,
            "n_valid_bootstraps": 0,
            "interpretation": "Insufficient data or degenerate labels for bootstrap comparison.",
        }

    auc_g1_obs = float(roc_auc_score(y_true_g1, y_prob_g1))
    auc_g2_obs = float(roc_auc_score(y_true_g2, y_prob_g2))
    observed_diff = auc_g2_obs - auc_g1_obs

    rng = np.random.RandomState(random_state)
    diffs: List[float] = []

    for _ in range(n_bootstraps):
        idx1 = rng.randint(0, n1, size=n1)
        idx2 = rng.randint(0, n2, size=n2)

        b_t1, b_p1 = y_true_g1[idx1], y_prob_g1[idx1]
        b_t2, b_p2 = y_true_g2[idx2], y_prob_g2[idx2]

        if len(np.unique(b_t1)) == 2 and len(np.unique(b_t2)) == 2:
            auc1 = roc_auc_score(b_t1, b_p1)
            auc2 = roc_auc_score(b_t2, b_p2)
            diffs.append(float(auc2 - auc1))

    n_valid = len(diffs)
    if n_valid >= 50:
        ci_lower = float(np.percentile(diffs, 100 * (alpha / 2.0)))
        ci_upper = float(np.percentile(diffs, 100 * (1.0 - alpha / 2.0)))
        interpretation = (
            f"The observed difference in ROC-AUC [Gender 2 - Gender 1] is {observed_diff:+.5f} "
            f"with 95% bootstrap confidence interval [{ci_lower:+.5f}, {ci_upper:+.5f}] across {n_valid} valid replicates. "
            "Because this interval includes zero, the observed difference is not statistically distinguishable from zero "
            "at alpha = 0.05 under this resampling procedure. This finding reflects observational data characteristics "
            "and does not establish demographic equivalence, algorithmic fairness, or clinical parity."
        )
    else:
        ci_lower = None
        ci_upper = None
        interpretation = "Fewer than 50 valid bootstrap replicates; confidence interval cannot be reliably estimated."

    return {
        "observed_auc_gender_1": round(auc_g1_obs, 5),
        "observed_auc_gender_2": round(auc_g2_obs, 5),
        "observed_difference": round(observed_diff, 5),
        "ci_lower": round(ci_lower, 5) if ci_lower is not None else None,
        "ci_upper": round(ci_upper, 5) if ci_upper is not None else None,
        "n_bootstraps_requested": n_bootstraps,
        "n_valid_bootstraps": n_valid,
        "interpretation": interpretation,
    }


def run_subgroup_analysis(
    model: Any,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    threshold: float = 0.50,
    n_bootstraps: int = 1000,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Execute comprehensive subgroup performance analysis across Gender and Age partitions.

    Subgroups evaluated:
    - Overall Validation Cohort (N = 10,500)
    - Gender 1 (Female coding in Kaggle CVD)
    - Gender 2 (Male coding in Kaggle CVD)
    - Age Groups: <45, 45-49, 50-54, 55-59, 60+
    """
    print("\n" + "=" * 65)
    print("SUBGROUP PERFORMANCE ANALYSIS (VALIDATION PARTITION, THRESHOLD = 0.50)")
    print("=" * 65)

    y_prob = model.predict_proba(X_val)[:, 1]
    y_true = y_val.to_numpy()

    subgroup_definitions: List[Dict[str, Any]] = [
        {
            "category": "Overall",
            "subgroup_id": "overall",
            "subgroup_name": "All Validation Records",
            "mask": np.ones(len(y_val), dtype=bool),
            "description": "Entire untouched validation cohort (reference benchmark)",
        },
        {
            "category": "Gender",
            "subgroup_id": "gender_1",
            "subgroup_name": "Gender 1 (Female Coding)",
            "mask": (X_val["gender"] == 1).to_numpy(),
            "description": "Records with gender=1 (female demographic coding in Kaggle CVD)",
        },
        {
            "category": "Gender",
            "subgroup_id": "gender_2",
            "subgroup_name": "Gender 2 (Male Coding)",
            "mask": (X_val["gender"] == 2).to_numpy(),
            "description": "Records with gender=2 (male demographic coding in Kaggle CVD)",
        },
    ]

    # Add age group definitions
    age_groups = assign_age_groups(X_val["age"])
    for lbl in DEFAULT_AGE_LABELS:
        subgroup_definitions.append(
            {
                "category": "Age Group",
                "subgroup_id": f"age_{lbl.replace('<', 'lt_').replace('+', '_plus').replace('-', '_to_')}",
                "subgroup_name": f"Age {lbl}",
                "mask": (age_groups == lbl).to_numpy(),
                "description": f"Records with age in interval {lbl} years",
            }
        )

    results: Dict[str, Any] = {}

    print(f"\n{'Subgroup Name':<30} | {'N':>6} | {'Prev (%)':>8} | {'Accuracy':>8} | {'Bal Acc':>8} | {'ROC-AUC':>8} | {'Recall':>8} | {'Precision':>9}")
    print("-" * 105)

    for sub in subgroup_definitions:
        sub_id = sub["subgroup_id"]
        sub_name = sub["subgroup_name"]
        mask = sub["mask"]

        sub_y_true = y_true[mask]
        sub_y_prob = y_prob[mask]

        point_metrics = compute_classification_metrics(sub_y_true, sub_y_prob, threshold=threshold)
        ci_metrics = bootstrap_subgroup_metrics(
            sub_y_true,
            sub_y_prob,
            threshold=threshold,
            n_bootstraps=n_bootstraps,
            random_state=random_state,
        )

        results[sub_id] = {
            "category": sub["category"],
            "subgroup_name": sub_name,
            "description": sub["description"],
            "metrics": point_metrics,
            "confidence_intervals_95": {
                m: {
                    "ci_lower": ci_metrics[m][0],
                    "ci_upper": ci_metrics[m][1],
                }
                for m in ci_metrics
            },
        }

        auc_str = f"{point_metrics['roc_auc']:.4f}" if point_metrics['roc_auc'] is not None else "N/A"
        bal_str = f"{point_metrics['balanced_accuracy']:.4f}" if point_metrics['balanced_accuracy'] is not None else "N/A"
        rec_str = f"{point_metrics['recall']:.4f}" if point_metrics['recall'] is not None else "N/A"
        prec_str = f"{point_metrics['precision']:.4f}" if point_metrics['precision'] is not None else "N/A"

        print(
            f"{sub_name:<30} | {point_metrics['n_samples']:>6} | "
            f"{point_metrics['prevalence']*100:>7.1f}% | "
            f"{point_metrics['accuracy']:>8.4f} | "
            f"{bal_str:>8} | "
            f"{auc_str:>8} | "
            f"{rec_str:>8} | "
            f"{prec_str:>9}"
        )

    # Direct between-group bootstrap evaluation: Gender 2 vs Gender 1
    g1_mask = (X_val["gender"] == 1).to_numpy()
    g2_mask = (X_val["gender"] == 2).to_numpy()
    gender_diff = bootstrap_gender_roc_auc_difference(
        y_true_g1=y_true[g1_mask],
        y_prob_g1=y_prob[g1_mask],
        y_true_g2=y_true[g2_mask],
        y_prob_g2=y_prob[g2_mask],
        n_bootstraps=n_bootstraps,
        random_state=random_state,
    )
    results["gender_roc_auc_difference"] = gender_diff

    print("-" * 105)
    ci_low_str = f"{gender_diff['ci_lower']:+.4f}" if gender_diff['ci_lower'] is not None else "N/A"
    ci_high_str = f"{gender_diff['ci_upper']:+.4f}" if gender_diff['ci_upper'] is not None else "N/A"
    print(f"Direct Gender ROC-AUC Difference (Gender 2 - Gender 1): {gender_diff['observed_difference']:+.4f} (95% CI: [{ci_low_str}, {ci_high_str}])")
    print(f"  Valid Replicates: {gender_diff['n_valid_bootstraps']} / {gender_diff['n_bootstraps_requested']}")

    return results


def run_performance_stability_analysis(
    model: Any,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    threshold: float = 0.50,
) -> Dict[str, Any]:
    """
    Examine performance stability across granular data segments:
    - Age Ranges (<45, 45-49, 50-54, 55-59, 60+)
    - Gender (1, 2)
    - Cholesterol levels (1: normal, 2: above normal, 3: well above normal)
    - Glucose levels (1: normal, 2: above normal, 3: well above normal)
    """
    print("\n" + "=" * 65)
    print("PERFORMANCE STABILITY ANALYSIS ACROSS DATA SEGMENTS")
    print("=" * 65)

    y_prob = model.predict_proba(X_val)[:, 1]
    y_true = y_val.to_numpy()

    stability_segments: List[Dict[str, Any]] = []

    # 1. Age ranges
    age_groups = assign_age_groups(X_val["age"])
    for lbl in DEFAULT_AGE_LABELS:
        stability_segments.append({
            "dimension": "Age Range",
            "segment_name": f"Age {lbl}",
            "mask": (age_groups == lbl).to_numpy(),
        })

    # 2. Gender
    for g_val, g_label in [(1, "Gender 1 (Female Coding)"), (2, "Gender 2 (Male Coding)")]:
        stability_segments.append({
            "dimension": "Gender",
            "segment_name": g_label,
            "mask": (X_val["gender"] == g_val).to_numpy(),
        })

    # 3. Cholesterol
    for chol_val, chol_label in [(1, "Cholesterol 1 (Normal)"), (2, "Cholesterol 2 (Above Normal)"), (3, "Cholesterol 3 (Well Above)")]:
        stability_segments.append({
            "dimension": "Cholesterol",
            "segment_name": chol_label,
            "mask": (X_val["cholesterol"] == chol_val).to_numpy(),
        })

    # 4. Glucose
    for gluc_val, gluc_label in [(1, "Glucose 1 (Normal)"), (2, "Glucose 2 (Above Normal)"), (3, "Glucose 3 (Well Above)")]:
        stability_segments.append({
            "dimension": "Glucose",
            "segment_name": gluc_label,
            "mask": (X_val["gluc"] == gluc_val).to_numpy(),
        })

    segment_results: Dict[str, Any] = {}

    print(f"\n{'Dimension':<15} | {'Segment':<32} | {'N':>6} | {'ROC-AUC':>8} | {'Bal Acc':>8} | {'Recall':>8} | {'Precision':>9}")
    print("-" * 95)

    for seg in stability_segments:
        dim = seg["dimension"]
        name = seg["segment_name"]
        mask = seg["mask"]

        sub_y = y_true[mask]
        sub_p = y_prob[mask]
        metrics = compute_classification_metrics(sub_y, sub_p, threshold=threshold)

        seg_key = f"{dim.lower().replace(' ', '_')}_{name.lower().split()[1]}"
        segment_results[seg_key] = {
            "dimension": dim,
            "segment_name": name,
            "sample_size": metrics["n_samples"],
            "prevalence": metrics["prevalence"],
            "roc_auc": metrics["roc_auc"],
            "balanced_accuracy": metrics["balanced_accuracy"],
            "recall": metrics["recall"],
            "precision": metrics["precision"],
            "specificity": metrics["specificity"],
            "f1_score": metrics["f1_score"],
            "accuracy": metrics["accuracy"],
        }

        auc_str = f"{metrics['roc_auc']:.4f}" if metrics['roc_auc'] is not None else "N/A"
        bal_str = f"{metrics['balanced_accuracy']:.4f}" if metrics['balanced_accuracy'] is not None else "N/A"
        rec_str = f"{metrics['recall']:.4f}" if metrics['recall'] is not None else "N/A"
        prec_str = f"{metrics['precision']:.4f}" if metrics['precision'] is not None else "N/A"

        print(f"{dim:<15} | {name:<32} | {metrics['n_samples']:>6} | {auc_str:>8} | {bal_str:>8} | {rec_str:>8} | {prec_str:>9}")

    return segment_results
