"""
HeartGuard AI — Batch 3C: Model Error Analysis

Investigates discordant validation model predictions (False Positives and False Negatives)
on the untouched validation partition (N = 10,500) at decision threshold 0.50.

Methodological Constraints & Terminology:
- Uses strictly cautious framing: "validation record", "positive dataset label",
  "negative dataset label", "predicted probability of dataset class 1", "observed difference".
- No individual patient claims, medical diagnosis claims, or claims of latent pathology.
- Compares empirical feature distributions between:
  1. False Positives (predicted class 1, actual class 0) vs True Negatives (predicted class 0, actual class 0)
  2. False Negatives (predicted class 0, actual class 1) vs True Positives (predicted class 1, actual class 1)
- Age 60+ Subgroup Context:
  In the 60+ group (prevalence 67.24%, 1,289 / 1,917 positive dataset labels), the model at threshold 0.50
  exhibits 89.60% recall and 30.25% specificity (438 false positives out of 628 actual negatives).
  In this group, 83.10% of records receive predicted probability >= 0.50 (mean predicted probability 0.6758).
  This is documented as an observed prediction pattern of the trained model at threshold 0.50,
  reflecting the joint empirical distribution of age and associated covariates at this threshold,
  rather than attributable to prevalence alone or isolated tree splits.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# Local imports
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from subgroup_analysis import DEFAULT_AGE_BINS, DEFAULT_AGE_LABELS, assign_age_groups


def categorize_validation_predictions(
    y_true: pd.Series,
    y_prob: np.ndarray,
    threshold: float = 0.50,
) -> pd.DataFrame:
    """
    Categorize each validation record into its confusion matrix outcome quadrant:
    - true_positive  (y_true=1, y_pred=1)
    - true_negative  (y_true=0, y_pred=0)
    - false_positive (y_true=0, y_pred=1)
    - false_negative (y_true=1, y_pred=0)
    """
    indices = y_true.index.to_numpy()
    y_vals = y_true.to_numpy().astype(int)
    probs = np.asarray(y_prob).astype(float)
    preds = (probs >= threshold).astype(int)

    outcome_labels = []
    for t, p in zip(y_vals, preds):
        if t == 1 and p == 1:
            outcome_labels.append("true_positive")
        elif t == 0 and p == 0:
            outcome_labels.append("true_negative")
        elif t == 0 and p == 1:
            outcome_labels.append("false_positive")
        else:  # t == 1 and p == 0
            outcome_labels.append("false_negative")

    df_out = pd.DataFrame(
        {
            "original_index": indices,
            "y_true": y_vals,
            "predicted_prob": probs,
            "predicted_class": preds,
            "error_quadrant": outcome_labels,
        },
        index=y_true.index,
    )
    return df_out


def compute_error_proportions(df_categorized: pd.DataFrame) -> Dict[str, Any]:
    """
    Compute aggregate error counts and proportions across the validation cohort.
    """
    counts = df_categorized["error_quadrant"].value_counts().to_dict()
    tp = int(counts.get("true_positive", 0))
    tn = int(counts.get("true_negative", 0))
    fp = int(counts.get("false_positive", 0))
    fn = int(counts.get("false_negative", 0))

    n_total = len(df_categorized)
    total_errors = fp + fn
    total_correct = tp + tn

    fp_rate_negative = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0  # Fall-out (1 - Specificity)
    fn_rate_positive = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0  # Miss rate (1 - Recall)

    fp_share_of_errors = float(fp / total_errors) if total_errors > 0 else 0.0
    fn_share_of_errors = float(fn / total_errors) if total_errors > 0 else 0.0

    return {
        "n_validation_records": n_total,
        "quadrant_counts": {
            "true_positive": tp,
            "true_negative": tn,
            "false_positive": fp,
            "false_negative": fn,
        },
        "total_correct": total_correct,
        "total_errors": total_errors,
        "overall_error_rate": round(float(total_errors / n_total), 5),
        "overall_accuracy": round(float(total_correct / n_total), 5),
        "false_positive_rate_among_negatives": round(fp_rate_negative, 5),
        "false_negative_rate_among_positives": round(fn_rate_positive, 5),
        "false_positive_share_of_errors": round(fp_share_of_errors, 5),
        "false_negative_share_of_errors": round(fn_share_of_errors, 5),
    }


def compare_feature_profiles(
    X_val: pd.DataFrame,
    df_categorized: pd.DataFrame,
) -> Dict[str, Dict[str, Dict[str, float]]]:
    """
    Compute feature summary statistics (mean, std, median) across all 4 outcome quadrants.

    Allows direct empirical comparison of:
    1. False Positives vs True Negatives (Class 0 records receiving high vs low predicted probability)
    2. False Negatives vs True Positives (Class 1 records receiving low vs high predicted probability)
    """
    feature_profiles: Dict[str, Dict[str, Dict[str, float]]] = {}

    quadrants = ["true_negative", "false_positive", "false_negative", "true_positive"]

    for col in X_val.columns:
        feature_profiles[col] = {}
        for q in quadrants:
            mask = (df_categorized["error_quadrant"] == q).to_numpy()
            vals = X_val[col].to_numpy()[mask]
            # Filter non-finite
            clean_vals = vals[np.isfinite(vals)]
            if len(clean_vals) > 0:
                feature_profiles[col][q] = {
                    "mean": round(float(np.mean(clean_vals)), 3),
                    "std": round(float(np.std(clean_vals)), 3),
                    "median": round(float(np.median(clean_vals)), 3),
                    "p25": round(float(np.percentile(clean_vals, 25)), 3),
                    "p75": round(float(np.percentile(clean_vals, 75)), 3),
                }
            else:
                feature_profiles[col][q] = {
                    "mean": 0.0,
                    "std": 0.0,
                    "median": 0.0,
                    "p25": 0.0,
                    "p75": 0.0,
                }

    return feature_profiles


def analyze_subgroup_error_rates(
    X_val: pd.DataFrame,
    df_categorized: pd.DataFrame,
) -> Dict[str, Any]:
    """
    Investigate whether certain subgroups experience disproportionately higher
    False Positive or False Negative error rates.

    Evaluates:
    - Age Groups (<45, 45-49, 50-54, 55-59, 60+)
    - Gender (1: Female coding, 2: Male coding)
    - Cholesterol Levels (1, 2, 3)
    - Glucose Levels (1, 2, 3)
    - Systolic BP Tiers (<120: Normal/Optimal, 120-139: Prehypertension, >=140: Stage 1/2 Hypertension)
    """
    y_true = df_categorized["y_true"].to_numpy()
    y_pred = df_categorized["predicted_class"].to_numpy()

    # Define segmentations
    segmentations: Dict[str, pd.Series] = {
        "age_group": assign_age_groups(X_val["age"]),
        "gender": X_val["gender"].map({1: "Gender 1 (Female)", 2: "Gender 2 (Male)"}),
        "cholesterol": X_val["cholesterol"].map({1: "Cholesterol 1 (Normal)", 2: "Cholesterol 2 (Above)", 3: "Cholesterol 3 (Well Above)"}),
        "gluc": X_val["gluc"].map({1: "Glucose 1 (Normal)", 2: "Glucose 2 (Above)", 3: "Glucose 3 (Well Above)"}),
    }

    # Blood pressure tiers for error rate analysis
    bp_tiers = pd.Series("SBP 120-139", index=X_val.index)
    bp_tiers[X_val["ap_hi"] < 120] = "SBP <120 (Optimal/Normal)"
    bp_tiers[X_val["ap_hi"] >= 140] = "SBP >=140 (Elevated/Hypertensive)"
    segmentations["sbp_tier"] = bp_tiers

    breakdown_results: Dict[str, Dict[str, Any]] = {}

    for seg_name, seg_series in segmentations.items():
        breakdown_results[seg_name] = {}
        for val in seg_series.dropna().unique():
            mask = (seg_series == val).to_numpy()
            sub_true = y_true[mask]
            sub_pred = y_pred[mask]

            n_sub = len(sub_true)
            n_pos = int(np.sum(sub_true == 1))
            n_neg = int(np.sum(sub_true == 0))

            tp = int(np.sum((sub_true == 1) & (sub_pred == 1)))
            tn = int(np.sum((sub_true == 0) & (sub_pred == 0)))
            fp = int(np.sum((sub_true == 0) & (sub_pred == 1)))
            fn = int(np.sum((sub_true == 1) & (sub_pred == 0)))

            fp_rate = float(fp / n_neg) if n_neg > 0 else 0.0
            fn_rate = float(fn / n_pos) if n_pos > 0 else 0.0
            err_rate = float((fp + fn) / n_sub) if n_sub > 0 else 0.0

            breakdown_results[seg_name][str(val)] = {
                "n_records": n_sub,
                "n_actual_positive": n_pos,
                "n_actual_negative": n_neg,
                "true_positive": tp,
                "true_negative": tn,
                "false_positive": fp,
                "false_negative": fn,
                "false_positive_rate": round(fp_rate, 5),
                "false_negative_rate": round(fn_rate, 5),
                "subgroup_error_rate": round(err_rate, 5),
            }

    return breakdown_results


def run_error_analysis(
    X_val: pd.DataFrame,
    y_val: pd.Series,
    y_prob: np.ndarray,
    threshold: float = 0.50,
) -> Dict[str, Any]:
    """
    Execute complete validation error analysis.
    """
    print("\n" + "=" * 65)
    print("VALIDATION ERROR ANALYSIS (THRESHOLD = 0.50)")
    print("=" * 65)

    df_cat = categorize_validation_predictions(y_val, y_prob, threshold=threshold)
    proportions = compute_error_proportions(df_cat)
    feature_profiles = compare_feature_profiles(X_val, df_cat)
    subgroup_errors = analyze_subgroup_error_rates(X_val, df_cat)

    print(f"Total Validation Records: {proportions['n_validation_records']:,}")
    print(f"  - True Positives  (TP): {proportions['quadrant_counts']['true_positive']:,} ({proportions['quadrant_counts']['true_positive']/len(df_cat):.1%})")
    print(f"  - True Negatives  (TN): {proportions['quadrant_counts']['true_negative']:,} ({proportions['quadrant_counts']['true_negative']/len(df_cat):.1%})")
    print(f"  - False Positives (FP): {proportions['quadrant_counts']['false_positive']:,} ({proportions['quadrant_counts']['false_positive']/len(df_cat):.1%})")
    print(f"  - False Negatives (FN): {proportions['quadrant_counts']['false_negative']:,} ({proportions['quadrant_counts']['false_negative']/len(df_cat):.1%})")
    print(f"Overall Error Rate:       {proportions['overall_error_rate']:.1%}")
    print(f"FP Rate among actual 0s:  {proportions['false_positive_rate_among_negatives']:.1%}")
    print(f"FN Rate among actual 1s:  {proportions['false_negative_rate_among_positives']:.1%}")
    print(f"Share of Errors that are FP: {proportions['false_positive_share_of_errors']:.1%}")
    print(f"Share of Errors that are FN: {proportions['false_negative_share_of_errors']:.1%}")

    return {
        "error_proportions": proportions,
        "feature_profiles": feature_profiles,
        "subgroup_error_breakdown": subgroup_errors,
    }
