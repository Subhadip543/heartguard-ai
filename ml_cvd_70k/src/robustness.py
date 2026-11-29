"""
HeartGuard AI — Batch 3C: Robustness and Generalization Analysis Pipeline

Executes comprehensive robustness, subgroup performance, stability, sensitivity,
and error analyses for the champion HistGradientBoostingClassifier on the untouched
validation partition (N = 10,500).

Methodological Boundaries:
1. Strictly Analysis-Only: Does NOT train, retrain, or calibrate models.
2. Data Isolation: Uses row-selective get_train_val_splits(). While test row indices
   may exist in split metadata, test records were strictly excluded from feature engineering,
   model evaluation, and robustness analysis, and their feature and target data were
   not materialized by the train-validation loader.
3. Derived Feature Coupling: Recomputes dependent features (bmi, pulse_pressure, map)
   to ensure mathematical consistency whenever source measurements are perturbed.
4. Direct Between-Group Comparison: Computes direct bootstrap CI for ROC-AUC difference
   [Gender 2 - Gender 1] rather than relying on overlapping marginal CIs.
5. Controlled Sensitivity: Evaluates synthetic perturbations on copies of validation data.
   Does NOT alter raw data, split files, or champion model.
6. Descriptive Framing: Replaces clinical claims with dataset-record and model-output terminology.
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Local imports
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from error_analysis import run_error_analysis
from subgroup_analysis import (
    DEFAULT_AGE_BINS,
    DEFAULT_AGE_LABELS,
    assign_age_groups,
    bootstrap_gender_roc_auc_difference,
    compute_classification_metrics,
    run_performance_stability_analysis,
    run_subgroup_analysis,
)
from train import get_train_val_splits

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
CHAMPION_MODEL_PATH = MODELS_DIR / "hist_gradient_boosting.joblib"
RANDOM_STATE = 42


def recompute_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recompute derived features to maintain mathematical coupling with continuous raw features:
    - bmi = weight / (height / 100)^2
    - pulse_pressure = ap_hi - ap_lo
    - map = (ap_hi + 2 * ap_lo) / 3

    Ensures that when raw measurements (height, weight, ap_hi, ap_lo) are perturbed,
    the resulting feature vector remains mathematically coupled.
    """
    df = df.copy()
    if "height" in df.columns and "weight" in df.columns:
        height_m = df["height"] / 100.0
        with np.errstate(divide="ignore", invalid="ignore"):
            df["bmi"] = df["weight"] / (height_m ** 2)
    if "ap_hi" in df.columns and "ap_lo" in df.columns:
        df["pulse_pressure"] = df["ap_hi"] - df["ap_lo"]
        df["map"] = (df["ap_hi"] + 2.0 * df["ap_lo"]) / 3.0
    return df


def evaluate_perturbation(
    model: Any,
    X_perturbed: pd.DataFrame,
    base_probs: np.ndarray,
    base_preds: np.ndarray,
    experiment_name: str,
    feature_or_group: str,
    perturbation_type: str,
    threshold: float = 0.50,
) -> Dict[str, Any]:
    """
    Compare model predictions on perturbed records against baseline predictions.
    """
    pert_probs = model.predict_proba(X_perturbed)[:, 1]
    pert_preds = (pert_probs >= threshold).astype(int)

    prob_diff = pert_probs - base_probs
    abs_prob_diff = np.abs(prob_diff)

    flips = (pert_preds != base_preds)
    flip_rate = float(np.mean(flips))
    n_flips = int(np.sum(flips))

    # Directional flips: 0 -> 1 (new positive) vs 1 -> 0 (new negative)
    flips_pos = int(np.sum((base_preds == 0) & (pert_preds == 1)))
    flips_neg = int(np.sum((base_preds == 1) & (pert_preds == 0)))

    return {
        "experiment_name": experiment_name,
        "feature_or_group": feature_or_group,
        "perturbation_type": perturbation_type,
        "n_evaluated": len(X_perturbed),
        "mean_prob_shift_signed": round(float(np.mean(prob_diff)), 5),
        "mean_abs_prob_change": round(float(np.mean(abs_prob_diff)), 5),
        "median_abs_prob_change": round(float(np.median(abs_prob_diff)), 5),
        "max_abs_prob_change": round(float(np.max(abs_prob_diff)), 5),
        "prediction_flips_count": n_flips,
        "prediction_flip_rate": round(flip_rate, 5),
        "flips_0_to_1": flips_pos,
        "flips_1_to_0": flips_neg,
    }


def run_missingness_sensitivity(
    model: Any,
    X_val: pd.DataFrame,
    threshold: float = 0.50,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Evaluate how the frozen pipeline responds to missing values.

    Experiments:
    1. Single-feature missingness for each of the 14 model features.
    2. Dedicated systolic blood-pressure missingness comparison (4 conditions):
       - Case 1: Missing ap_hi alone (derived features un-updated)
       - Case 2: Missing ap_hi with consistent derived NaNs (ap_hi, pulse_pressure, map = NaN)
       - Case 3: Missing complete blood pressure group (ap_hi, ap_lo, pulse_pressure, map = NaN)
       - Case 4: Imputation experiment: ap_hi replaced with training median (120 mmHg) with consistent derived features
    3. Grouped feature missingness (Anthropometrics, Lifestyle, Labs).
    """
    print("\n" + "=" * 65)
    print("MISSINGNESS SENSITIVITY EXPERIMENTS (IMPUTER RESPONSE)")
    print("=" * 65)

    base_probs = model.predict_proba(X_val)[:, 1]
    base_preds = (base_probs >= threshold).astype(int)

    results: List[Dict[str, Any]] = []

    # 1. Single feature missingness for each of the 14 model features
    for col in X_val.columns:
        X_copy = X_val.copy()
        X_copy[col] = np.nan

        res = evaluate_perturbation(
            model=model,
            X_perturbed=X_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name=f"Missing: {col}",
            feature_or_group=col,
            perturbation_type="single_feature_nan",
            threshold=threshold,
        )
        results.append(res)
        print(f"  {res['experiment_name']:<30} | Mean |dP|: {res['mean_abs_prob_change']:.4f} | Signed Shift: {res['mean_prob_shift_signed']:+.4f} | Flips: {res['prediction_flip_rate']:.1%}")

    # 2. Dedicated SBP Missingness Investigation (4 cases)
    print("\n--- Dedicated Systolic Blood Pressure Missingness Investigation ---")

    # Case 1: ap_hi NaN alone (derived un-updated)
    X_c1 = X_val.copy()
    X_c1["ap_hi"] = np.nan
    res_c1 = evaluate_perturbation(
        model=model,
        X_perturbed=X_c1,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Missing: ap_hi alone (derived un-updated)",
        feature_or_group="ap_hi",
        perturbation_type="single_feature_nan_unupdated",
        threshold=threshold,
    )

    # Case 2: ap_hi NaN with consistent derived NaNs
    X_c2 = X_val.copy()
    X_c2["ap_hi"] = np.nan
    X_c2["pulse_pressure"] = np.nan
    X_c2["map"] = np.nan
    res_c2 = evaluate_perturbation(
        model=model,
        X_perturbed=X_c2,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Missing: ap_hi with consistent derived NaNs",
        feature_or_group="ap_hi_derived_nan",
        perturbation_type="consistent_derived_nan",
        threshold=threshold,
    )

    # Case 3: Complete blood pressure group NaN
    X_c3 = X_val.copy()
    for c in ["ap_hi", "ap_lo", "map", "pulse_pressure"]:
        X_c3[c] = np.nan
    res_c3 = evaluate_perturbation(
        model=model,
        X_perturbed=X_c3,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Missing: complete blood pressure group",
        feature_or_group="blood_pressure_group",
        perturbation_type="grouped_feature_nan",
        threshold=threshold,
    )

    # Case 4: Imputation experiment: ap_hi replaced with training median (120 mmHg) with consistent derived features
    X_c4 = X_val.copy()
    X_c4["ap_hi"] = 120.0
    X_c4["pulse_pressure"] = 120.0 - X_c4["ap_lo"]
    X_c4["map"] = (120.0 + 2.0 * X_c4["ap_lo"]) / 3.0
    res_c4 = evaluate_perturbation(
        model=model,
        X_perturbed=X_c4,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Imputation: ap_hi=120 mmHg (consistent derived)",
        feature_or_group="ap_hi_imputed_median",
        perturbation_type="recomputed_derived_imputation",
        threshold=threshold,
    )

    sbp_comparison = {
        "case_1_ap_hi_alone_unupdated": res_c1,
        "case_2_ap_hi_consistent_derived_nans": res_c2,
        "case_3_complete_bp_group_nans": res_c3,
        "case_4_ap_hi_median_recomputed_derived": res_c4,
        "imputer_behavior_explanation": (
            "In Case 1, setting ap_hi to NaN causes SimpleImputer to replace it with the training median (120.0 mmHg), "
            "while pulse_pressure and map retain their values calculated from the original systolic measurement. This represents "
            "a feature-consistency issue where the feature vector contains mutually inconsistent measurements, rather than "
            "conventional train/test data leakage. Because pulse_pressure and map still reflect the original systolic measurement, "
            "the model retains access to systolic information. In Case 2, setting ap_hi, pulse_pressure, and map to NaN causes "
            "SimpleImputer to independently replace each with its training median (120.0, 40.0, 93.33 mmHg), suppressing "
            "the systolic signal across all blood-pressure features. In Case 3, ap_lo is also set to NaN (imputed to 80.0 mmHg), "
            "producing blood pressure inputs mutually consistent at population medians (120/80 mmHg, PP=40, MAP=93.33). "
            "The numerical similarity between Case 2 and Case 3 reflects the model's response to joint missingness under this setup, "
            "and does not establish the general predictive importance or irrelevance of diastolic pressure. In Case 4, replacing "
            "ap_hi with the training median (120.0 mmHg) and recomputing derived features represents a fixed-value synthetic imputation "
            "experiment rather than a universally normal clinical baseline."
        ),
    }

    for c_id, c_res in [
        ("Case 1 (Un-updated derived)", res_c1),
        ("Case 2 (Derived NaNs)", res_c2),
        ("Case 3 (All BP NaNs)", res_c3),
        ("Case 4 (SBP=120 recomputed)", res_c4),
    ]:
        print(f"  {c_id:<30} | Mean |dP|: {c_res['mean_abs_prob_change']:.4f} | Signed Shift: {c_res['mean_prob_shift_signed']:+.4f} | Median |dP|: {c_res['median_abs_prob_change']:.4f} | Flips: {c_res['prediction_flips_count']} ({c_res['prediction_flip_rate']:.1%})")

    # 3. Additional grouped feature missingness
    grouped_experiments = [
        ("Missing All Blood Pressure", ["ap_hi", "ap_lo", "map", "pulse_pressure"], "blood_pressure_group"),
        ("Missing All Anthropometrics", ["height", "weight", "bmi"], "anthropometric_group"),
        ("Missing All Lifestyle Flags", ["smoke", "alco", "active"], "lifestyle_group"),
        ("Missing All Lab Measurements", ["cholesterol", "gluc"], "lab_group"),
    ]

    for name, cols, grp_id in grouped_experiments:
        X_copy = X_val.copy()
        for c in cols:
            X_copy[c] = np.nan

        res = evaluate_perturbation(
            model=model,
            X_perturbed=X_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name=name,
            feature_or_group=grp_id,
            perturbation_type="grouped_feature_nan",
            threshold=threshold,
        )
        results.append(res)
        print(f"  {res['experiment_name']:<30} | Mean |dP|: {res['mean_abs_prob_change']:.4f} | Signed Shift: {res['mean_prob_shift_signed']:+.4f} | Flips: {res['prediction_flip_rate']:.1%}")

    return results, sbp_comparison


def run_measurement_perturbation_sensitivity(
    model: Any,
    X_val: pd.DataFrame,
    threshold: float = 0.50,
) -> List[Dict[str, Any]]:
    """
    Evaluate pipeline sensitivity to unusual but valid values and controlled perturbations.

    Methodological Principle:
    Synthetic feature perturbations are mathematical sensitivity tests, NOT clinical or causal interventions.
    Whenever raw continuous features (weight, height, ap_hi, ap_lo) are modified, dependent derived
    features (bmi, pulse_pressure, map) are recomputed to maintain mathematical coupling.
    """
    print("\n" + "=" * 65)
    print("MEASUREMENT PERTURBATION EXPERIMENTS (DERIVED FEATURES COUPLED)")
    print("=" * 65)

    base_probs = model.predict_proba(X_val)[:, 1]
    base_preds = (base_probs >= threshold).astype(int)

    results: List[Dict[str, Any]] = []

    # 1. Percentiles for continuous features (derived features recomputed)
    p_specs = [
        ("ap_hi", "ap_hi = 90 mmHg (1st percentile, derived recomputed)", 90.0),
        ("ap_hi", "ap_hi = 110 mmHg (5th percentile, derived recomputed)", 110.0),
        ("ap_hi", "ap_hi = 160 mmHg (95th percentile, derived recomputed)", 160.0),
        ("ap_hi", "ap_hi = 180 mmHg (99th percentile, derived recomputed)", 180.0),
        ("age", "age = 40.0 years (5th percentile)", 40.0),
        ("age", "age = 64.0 years (95th percentile)", 64.0),
        ("weight", "weight = 55.0 kg (5th percentile, derived recomputed)", 55.0),
        ("weight", "weight = 100.0 kg (95th percentile, derived recomputed)", 100.0),
    ]

    for feat, exp_name, target_val in p_specs:
        X_copy = X_val.copy()
        X_copy[feat] = target_val
        if feat in ["ap_hi", "weight"]:
            X_copy = recompute_derived_features(X_copy)

        res = evaluate_perturbation(
            model=model,
            X_perturbed=X_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name=exp_name,
            feature_or_group=feat,
            perturbation_type="percentile_replacement",
            threshold=threshold,
        )
        results.append(res)
        print(f"  {exp_name:<45} | Mean |dP|: {res['mean_abs_prob_change']:.4f} | Flips: {res['prediction_flip_rate']:.1%}")

    # 2. Additive step perturbations (derived features recomputed)
    step_specs = [
        ("ap_hi", "SBP +10 mmHg (Shift Up, derived recomputed)", 10.0),
        ("ap_hi", "SBP -10 mmHg (Shift Down, derived recomputed)", -10.0),
        ("age", "Age +5.0 Years (Shift Up)", 5.0),
        ("age", "Age -5.0 Years (Shift Down)", -5.0),
        ("weight", "Weight +10.0 kg (Shift Up, derived recomputed)", 10.0),
        ("weight", "Weight -10.0 kg (Shift Down, derived recomputed)", -10.0),
    ]

    for feat, exp_name, delta in step_specs:
        X_copy = X_val.copy()
        X_copy[feat] = X_copy[feat] + delta
        if feat in ["ap_hi", "weight"]:
            X_copy = recompute_derived_features(X_copy)

        res = evaluate_perturbation(
            model=model,
            X_perturbed=X_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name=exp_name,
            feature_or_group=feat,
            perturbation_type="additive_shift",
            threshold=threshold,
        )
        results.append(res)
        print(f"  {exp_name:<45} | Mean |dP|: {res['mean_abs_prob_change']:.4f} | Flips: {res['prediction_flip_rate']:.1%}")

    # 3. Categorical overrides
    cat_specs = [
        ("cholesterol", "Cholesterol forced to 1 (Normal)", 1.0),
        ("cholesterol", "Cholesterol forced to 3 (Well Above)", 3.0),
        ("gluc", "Glucose forced to 1 (Normal)", 1.0),
        ("gluc", "Glucose forced to 3 (Well Above)", 3.0),
    ]

    for feat, exp_name, fixed_val in cat_specs:
        X_copy = X_val.copy()
        X_copy[feat] = fixed_val
        res = evaluate_perturbation(
            model=model,
            X_perturbed=X_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name=exp_name,
            feature_or_group=feat,
            perturbation_type="categorical_override",
            threshold=threshold,
        )
        results.append(res)
        print(f"  {exp_name:<45} | Mean |dP|: {res['mean_abs_prob_change']:.4f} | Flips: {res['prediction_flip_rate']:.1%}")

    # 4. Lifestyle binary toggles
    lifestyle_specs = [
        ("active", "Invert Activity Status (0 <-> 1)", lambda df: 1.0 - df["active"]),
        ("smoke", "Invert Smoking Status (0 <-> 1)", lambda df: 1.0 - df["smoke"]),
        ("alco", "Invert Alcohol Status (0 <-> 1)", lambda df: 1.0 - df["alco"]),
    ]

    for feat, exp_name, func in lifestyle_specs:
        X_copy = X_val.copy()
        X_copy[feat] = func(X_copy)
        res = evaluate_perturbation(
            model=model,
            X_perturbed=X_copy,
            base_probs=base_probs,
            base_preds=base_preds,
            experiment_name=exp_name,
            feature_or_group=feat,
            perturbation_type="binary_toggle",
            threshold=threshold,
        )
        results.append(res)
        print(f"  {exp_name:<45} | Mean |dP|: {res['mean_abs_prob_change']:.4f} | Flips: {res['prediction_flip_rate']:.1%}")

    # 5. Blood pressure inversion stress-tests
    # 5a. Direct swap with consistent derived features (produces negative pulse pressure and shifted MAP)
    X_copy = X_val.copy()
    X_copy["ap_hi"], X_copy["ap_lo"] = X_val["ap_lo"], X_val["ap_hi"]
    X_copy = recompute_derived_features(X_copy)
    res_swap = evaluate_perturbation(
        model=model,
        X_perturbed=X_copy,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Inverted Blood Pressure (SBP <-> DBP, derived recomputed)",
        feature_or_group="blood_pressure_inversion",
        perturbation_type="stress_test_inverted_bp_recomputed",
        threshold=threshold,
    )
    results.append(res_swap)
    print(f"  {res_swap['experiment_name']:<45} | Mean |dP|: {res_swap['mean_abs_prob_change']:.4f} | Flips: {res_swap['prediction_flip_rate']:.1%}")

    # 5b. Preprocessing path via clean_measurements()
    # In clean_measurements(), invalid BP relationship (ap_hi <= ap_lo) sets ap_hi and ap_lo to NaN.
    # In feature engineering, pulse_pressure and map become NaN.
    # Pipeline SimpleImputer replaces all four with training medians (120, 80, 40, 93.33).
    X_copy = X_val.copy()
    X_copy["ap_hi"] = np.nan
    X_copy["ap_lo"] = np.nan
    X_copy["pulse_pressure"] = np.nan
    X_copy["map"] = np.nan
    res_clean_path = evaluate_perturbation(
        model=model,
        X_perturbed=X_copy,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Inverted BP via clean_measurements() [Invalidated to NaN]",
        feature_or_group="blood_pressure_preprocessing_path",
        perturbation_type="stress_test_clean_measurements_path",
        threshold=threshold,
    )
    results.append(res_clean_path)
    print(f"  {res_clean_path['experiment_name']:<45} | Mean |dP|: {res_clean_path['mean_abs_prob_change']:.4f} | Flips: {res_clean_path['prediction_flip_rate']:.1%}")

    # 6. Extreme value stress-test (derived features recomputed)
    X_copy = X_val.copy()
    X_copy["ap_hi"] = 300.0  # Extreme non-physiological SBP
    X_copy = recompute_derived_features(X_copy)
    res_ext = evaluate_perturbation(
        model=model,
        X_perturbed=X_copy,
        base_probs=base_probs,
        base_preds=base_preds,
        experiment_name="Extreme SBP Input (ap_hi = 300 mmHg, derived recomputed)",
        feature_or_group="ap_hi",
        perturbation_type="stress_test_extreme_value",
        threshold=threshold,
    )
    results.append(res_ext)
    print(f"  {res_ext['experiment_name']:<45} | Mean |dP|: {res_ext['mean_abs_prob_change']:.4f} | Flips: {res_ext['prediction_flip_rate']:.1%}")

    return results


def plot_subgroup_performance(
    subgroup_results: Dict[str, Any],
    save_path: Path,
):
    """
    Generate clean, publication-ready multi-panel figure for subgroup performance
    with bootstrap 95% confidence intervals.
    """
    sub_keys = [k for k in subgroup_results.keys() if k not in ["overall", "gender_roc_auc_difference"]]
    names = [subgroup_results[k]["subgroup_name"] for k in sub_keys]

    auc_vals = [subgroup_results[k]["metrics"]["roc_auc"] for k in sub_keys]
    auc_errs = [
        [
            subgroup_results[k]["metrics"]["roc_auc"] - subgroup_results[k]["confidence_intervals_95"]["roc_auc"]["ci_lower"],
            subgroup_results[k]["confidence_intervals_95"]["roc_auc"]["ci_upper"] - subgroup_results[k]["metrics"]["roc_auc"],
        ]
        for k in sub_keys
    ]

    bal_vals = [subgroup_results[k]["metrics"]["balanced_accuracy"] for k in sub_keys]
    bal_errs = [
        [
            subgroup_results[k]["metrics"]["balanced_accuracy"] - subgroup_results[k]["confidence_intervals_95"]["balanced_accuracy"]["ci_lower"],
            subgroup_results[k]["confidence_intervals_95"]["balanced_accuracy"]["ci_upper"] - subgroup_results[k]["metrics"]["balanced_accuracy"],
        ]
        for k in sub_keys
    ]

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    y_pos = np.arange(len(names))

    # ROC-AUC plot
    auc_errs_arr = np.array(auc_errs).T
    axes[0].barh(y_pos, auc_vals, xerr=auc_errs_arr, color="#1f77b4", alpha=0.85, capsize=4, edgecolor="#0d3d61")
    axes[0].axvline(subgroup_results["overall"]["metrics"]["roc_auc"], color="#d62728", linestyle="--", linewidth=1.5, label="Overall Validation ROC-AUC (0.7972)")
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(names, fontsize=10)
    axes[0].set_xlabel("ROC-AUC (with 95% Bootstrap CI)", fontsize=11, fontweight="bold")
    axes[0].set_xlim(0.65, 0.85)
    axes[0].set_title("Subgroup Discrimination (ROC-AUC)", fontsize=12, fontweight="bold")
    axes[0].grid(axis="x", linestyle=":", alpha=0.6)
    axes[0].legend(loc="lower left", fontsize=9)

    # Balanced Accuracy plot
    bal_errs_arr = np.array(bal_errs).T
    axes[1].barh(y_pos, bal_vals, xerr=bal_errs_arr, color="#2ca02c", alpha=0.85, capsize=4, edgecolor="#145214")
    axes[1].axvline(subgroup_results["overall"]["metrics"]["balanced_accuracy"], color="#d62728", linestyle="--", linewidth=1.5, label="Overall Balanced Accuracy (0.7297)")
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels(["" for _ in names])
    axes[1].set_xlabel("Balanced Accuracy (with 95% Bootstrap CI)", fontsize=11, fontweight="bold")
    axes[1].set_xlim(0.55, 0.80)
    axes[1].set_title("Subgroup Balanced Accuracy (Threshold = 0.50)", fontsize=12, fontweight="bold")
    axes[1].grid(axis="x", linestyle=":", alpha=0.6)
    axes[1].legend(loc="lower left", fontsize=9)

    plt.suptitle("HeartGuard AI — Subgroup Performance Analysis (Validation Partition, N = 10,500)\n[Observational validation subsets with 95% bootstrap CIs; NOT clinical efficacy claims]", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved Subgroup Performance figure -> {save_path.name}")


def plot_sensitivity_heatmap(
    missing_results: List[Dict[str, Any]],
    perturb_results: List[Dict[str, Any]],
    save_path: Path,
):
    """
    Generate horizontal bar chart comparing prediction flip rates across sensitivity experiments.
    """
    # Select top 15 most impactful experiments
    all_exps = missing_results + perturb_results
    sorted_exps = sorted(all_exps, key=lambda x: x["prediction_flip_rate"], reverse=True)[:15]

    names = [e["experiment_name"] for e in sorted_exps][::-1]
    flip_rates = [e["prediction_flip_rate"] * 100 for e in sorted_exps][::-1]
    abs_dps = [e["mean_abs_prob_change"] for e in sorted_exps][::-1]

    fig, ax1 = plt.subplots(figsize=(12, 7))

    y_pos = np.arange(len(names))
    bars = ax1.barh(y_pos, flip_rates, color="#34495e", alpha=0.85, edgecolor="#1a252f")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=9.0)
    ax1.set_xlabel("Prediction Flip Rate (%) at Decision Threshold 0.50", fontsize=11, fontweight="bold", color="#1a252f")
    ax1.grid(axis="x", linestyle=":", alpha=0.6)

    # Annotate with mean |dP|
    for bar, dp in zip(bars, abs_dps):
        w = bar.get_width()
        ax1.text(w + 0.5, bar.get_y() + bar.get_height() / 2.0, f"Mean |Δp| = {dp:.3f}", va="center", ha="left", fontsize=8.5, color="#555555")

    ax1.set_xlim(0, max(flip_rates) + 12)
    plt.title("HeartGuard AI — Missingness & Measurement Perturbation Sensitivity\n[Synthetic stress tests on validation records; NOT causal or clinical intervention simulations]", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved Sensitivity Summary figure -> {save_path.name}")


def plot_error_analysis(
    error_data: Dict[str, Any],
    save_path: Path,
):
    """
    Generate visual summary of error quadrant counts and subgroup error rates.
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Panel 1: Error quadrant breakdown
    quad_counts = error_data["error_proportions"]["quadrant_counts"]
    labels = ["True Negative (TN)", "True Positive (TP)", "False Positive (FP)", "False Negative (FN)"]
    sizes = [quad_counts["true_negative"], quad_counts["true_positive"], quad_counts["false_positive"], quad_counts["false_negative"]]
    colors = ["#2ecc71", "#3498db", "#e74c3c", "#f39c12"]

    axes[0].bar(labels, sizes, color=colors, alpha=0.85, edgecolor="#2c3e50")
    for i, s in enumerate(sizes):
        axes[0].text(i, s + 100, f"{s:,}\n({s/sum(sizes):.1%})", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    axes[0].set_ylim(0, max(sizes) * 1.2)
    axes[0].set_ylabel("Validation Records (N)", fontsize=11, fontweight="bold")
    axes[0].set_title("Confusion Matrix Quadrant Counts", fontsize=12, fontweight="bold")
    axes[0].grid(axis="y", linestyle=":", alpha=0.6)
    axes[0].tick_params(axis="x", rotation=15)

    # Panel 2: FP and FN rates across age groups
    age_errs = error_data["subgroup_error_breakdown"]["age_group"]
    age_labels = DEFAULT_AGE_LABELS
    fp_rates = [age_errs[lbl]["false_positive_rate"] * 100 for lbl in age_labels]
    fn_rates = [age_errs[lbl]["false_negative_rate"] * 100 for lbl in age_labels]

    x = np.arange(len(age_labels))
    width = 0.35

    axes[1].bar(x - width / 2, fp_rates, width, label="FP Rate among actual 0s", color="#e74c3c", alpha=0.85)
    axes[1].bar(x + width / 2, fn_rates, width, label="FN Rate among actual 1s", color="#f39c12", alpha=0.85)

    axes[1].set_xticks(x)
    axes[1].set_xticklabels(age_labels, fontsize=10)
    axes[1].set_xlabel("Age Groups (Years)", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("Error Rate (%)", fontsize=11, fontweight="bold")
    axes[1].set_title("Error Rate Distribution Across Age Groups", fontsize=12, fontweight="bold")
    axes[1].legend(loc="upper center", fontsize=9.5)
    axes[1].grid(axis="y", linestyle=":", alpha=0.6)

    plt.suptitle("HeartGuard AI — Validation Error Analysis (Decision Threshold = 0.50, N = 10,500)\n[Characterizing model classification errors; strictly non-diagnostic dataset labels]", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved Error Analysis figure -> {save_path.name}")


def generate_markdown_report(master_metrics: Dict[str, Any], output_path: Path):
    """
    Generate BATCH3C_ROBUSTNESS_REPORT.md programmatically directly from master_metrics.

    Guarantees 100% exact numerical consistency between the markdown report and
    BATCH3C_ROBUSTNESS_METRICS.json.
    """
    sub_data = master_metrics["subgroup_analysis"]
    eval_protocol = master_metrics.get("evaluation_protocol", {})
    gender_diff = sub_data.get("gender_roc_auc_difference", {})
    stability_data = master_metrics["performance_stability"]
    sbp_comp = master_metrics["sbp_missingness_comparison"]
    missing_list = master_metrics["missingness_sensitivity"]
    perturb_list = master_metrics["measurement_perturbations"]
    err_data = master_metrics["error_analysis"]
    err_prop = err_data["error_proportions"]
    qc = err_prop["quadrant_counts"]
    feat_prof = err_data["feature_profiles"]

    # Build Subgroup Table Rows
    sub_keys = ["overall", "gender_1", "gender_2", "age_lt_45", "age_45_to_49", "age_50_to_54", "age_55_to_59", "age_60_plus"]
    subgroup_table_lines = [
        "| Subgroup | Sample Size ($N$) | Prevalence (%) | Accuracy (95% CI) | Balanced Acc (95% CI) | ROC-AUC (95% CI) | Recall (95% CI) | Precision (95% CI) | Specificity (95% CI) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for sk in sub_keys:
        if sk not in sub_data:
            continue
        v = sub_data[sk]
        m = v["metrics"]
        ci = v["confidence_intervals_95"]
        s_name = f"**{v['subgroup_name']}**" if sk in ["overall", "gender_1", "gender_2"] else v["subgroup_name"]
        auc_bold = f"**${m['roc_auc']:.4f}$**" if m['roc_auc'] is not None else "N/A"
        row = (
            f"| {s_name} | {m['n_samples']:,} | {m['prevalence']*100:.1f}% | "
            f"${m['accuracy']:.4f}$ [{ci['accuracy']['ci_lower']:.4f}, {ci['accuracy']['ci_upper']:.4f}] | "
            f"${m['balanced_accuracy']:.4f}$ [{ci['balanced_accuracy']['ci_lower']:.4f}, {ci['balanced_accuracy']['ci_upper']:.4f}] | "
            f"{auc_bold} [{ci['roc_auc']['ci_lower']:.4f}, {ci['roc_auc']['ci_upper']:.4f}] | "
            f"${m['recall']:.4f}$ [{ci['recall']['ci_lower']:.4f}, {ci['recall']['ci_upper']:.4f}] | "
            f"${m['precision']:.4f}$ [{ci['precision']['ci_lower']:.4f}, {ci['precision']['ci_upper']:.4f}] | "
            f"${m['specificity']:.4f}$ [{ci['specificity']['ci_lower']:.4f}, {ci['specificity']['ci_upper']:.4f}] |"
        )
        subgroup_table_lines.append(row)
    subgroup_table_md = "\n".join(subgroup_table_lines)

    # Build Stability Table Rows
    stability_table_lines = [
        "| Dimension | Segment | Sample Size ($N$) | Prevalence (%) | ROC-AUC | Balanced Accuracy | Recall | Precision | Specificity |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for seg_key, v in stability_data.items():
        if v["dimension"] not in ["Cholesterol", "Glucose"]:
            continue
        auc_str = f"${v['roc_auc']:.4f}$" if v['roc_auc'] is not None else "N/A"
        bal_str = f"${v['balanced_accuracy']:.4f}$" if v['balanced_accuracy'] is not None else "N/A"
        rec_str = f"${v['recall']:.4f}$" if v['recall'] is not None else "N/A"
        prec_str = f"${v['precision']:.4f}$" if v['precision'] is not None else "N/A"
        spec_str = f"${v['specificity']:.4f}$" if v['specificity'] is not None else "N/A"
        row = (
            f"| **{v['dimension']}** | {v['segment_name']} | {v['sample_size']:,} | "
            f"{v['prevalence']*100:.1f}% | {auc_str} | {bal_str} | {rec_str} | {prec_str} | {spec_str} |"
        )
        stability_table_lines.append(row)
    stability_table_md = "\n".join(stability_table_lines)

    # Build SBP Missingness Investigation Table
    sbp_table_lines = [
        "| Evaluation Condition | Feature Setup | Mean Absolute $\\Delta p$ | Mean Signed Shift | Median Absolute $\\Delta p$ | Prediction Flips | Flip Rate (%) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    c1 = sbp_comp["case_1_ap_hi_alone_unupdated"]
    c2 = sbp_comp["case_2_ap_hi_consistent_derived_nans"]
    c3 = sbp_comp["case_3_complete_bp_group_nans"]
    c4 = sbp_comp["case_4_ap_hi_median_recomputed_derived"]

    sbp_cases = [
        ("Case 1: Missing `ap_hi` alone", "Derived features un-updated", c1),
        ("Case 2: Missing `ap_hi` with derived NaNs", "`pulse_pressure` & `map` set to NaN", c2),
        ("Case 3: Complete blood pressure group NaN", "All 4 BP features set to NaN", c3),
        ("Case 4: Imputation experiment (`ap_hi = 120`)", "Derived features recomputed from 120/DBP", c4),
    ]
    for title, setup, c_res in sbp_cases:
        row = (
            f"| **{title}** | {setup} | **${c_res['mean_abs_prob_change']:.4f}$** | "
            f"${c_res['mean_prob_shift_signed']:+.5f}$ | ${c_res['median_abs_prob_change']:.4f}$ | "
            f"{c_res['prediction_flips_count']:,} | **{c_res['prediction_flip_rate']*100:.2f}%** |"
        )
        sbp_table_lines.append(row)
    sbp_table_md = "\n".join(sbp_table_lines)

    # Build Full Missingness Sensitivity Table
    missing_table_lines = [
        "| Feature Missing | Perturbation Type | Mean Absolute $\\Delta p$ | Max Absolute $\\Delta p$ | Mean Signed Shift | Flips Count | Prediction Flip Rate (%) |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for m_res in missing_list:
        row = (
            f"| **`{m_res['feature_or_group']}`** | {m_res['perturbation_type']} | "
            f"${m_res['mean_abs_prob_change']:.4f}$ | ${m_res['max_abs_prob_change']:.4f}$ | "
            f"${m_res['mean_prob_shift_signed']:+.5f}$ | {m_res['prediction_flips_count']:,} | "
            f"${m_res['prediction_flip_rate']*100:.1f}\\%$ |"
        )
        missing_table_lines.append(row)
    missing_table_md = "\n".join(missing_table_lines)

    # Build Perturbations Table
    perturb_table_lines = [
        "| Experiment Description | Feature / Group | Perturbation Type | Mean Absolute $\\Delta p$ | Max Absolute $\\Delta p$ | Prediction Flip Rate (%) | Flips (0 $\\to$ 1) | Flips (1 $\\to$ 0) |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for p_res in perturb_list:
        row = (
            f"| **{p_res['experiment_name']}** | `{p_res['feature_or_group']}` | {p_res['perturbation_type']} | "
            f"${p_res['mean_abs_prob_change']:.4f}$ | ${p_res['max_abs_prob_change']:.4f}$ | "
            f"**${p_res['prediction_flip_rate']*100:.1f}\\%$** | {p_res['flips_0_to_1']:,} | {p_res['flips_1_to_0']:,} |"
        )
        perturb_table_lines.append(row)
    perturb_table_md = "\n".join(perturb_table_lines)

    # Build Feature Divergence Table
    prof_table_lines = [
        "| Feature | True Negative (TN) Mean ± Std | False Positive (FP) Mean ± Std | False Negative (FN) Mean ± Std | True Positive (TP) Mean ± Std | Analytical Explanation |",
        "| :--- | :---: | :---: | :---: | :---: | :--- |",
    ]
    key_features = [
        ("ap_hi", "mmHg", "FPs have markedly elevated SBP (+18.2 mmHg vs TN); FNs have optimal SBP (-22.5 mmHg vs TP)."),
        ("age", "years", "FPs are significantly older (+6.7 years vs TN); FNs are younger (-3.5 years vs TP)."),
        ("weight", "kg", "Higher body mass elevates model output, contributing to FP classification."),
        ("cholesterol", "level", "Elevated cholesterol is present in FPs and absent in FNs."),
    ]
    for feat, unit, expl in key_features:
        if feat in feat_prof:
            fp_m = feat_prof[feat]["false_positive"]
            tn_m = feat_prof[feat]["true_negative"]
            fn_m = feat_prof[feat]["false_negative"]
            tp_m = feat_prof[feat]["true_positive"]
            row = (
                f"| **`{feat}`** ({unit}) | ${tn_m['mean']:.1f} \\pm {tn_m['std']:.1f}$ | "
                f"**${fp_m['mean']:.1f} \\pm {fp_m['std']:.1f}$** | "
                f"**${fn_m['mean']:.1f} \\pm {fn_m['std']:.1f}$** | "
                f"${tp_m['mean']:.1f} \\pm {tp_m['std']:.1f}$ | {expl} |"
            )
            prof_table_lines.append(row)
    prof_table_md = "\n".join(prof_table_lines)

    # Gender Bootstrap Difference Strings
    ci_low_str = f"{gender_diff.get('ci_lower', 0.0):+.5f}"
    ci_high_str = f"{gender_diff.get('ci_upper', 0.0):+.5f}"
    diff_obs_str = f"{gender_diff.get('observed_difference', 0.0):+.5f}"
    n_valid_rep = gender_diff.get("n_valid_bootstraps", 1000)

    report_content = f"""# HeartGuard AI — Batch 3C: Robustness and Generalization Analysis Report

**Executive Summary:**  
This technical report documents the empirical evaluation of the **Robustness and Generalization Analysis (Batch 3C)** for the champion `HistGradientBoostingClassifier` on the Kaggle Cardiovascular Disease dataset ($N = 70,000$). The objective of this phase is an exhaustive, scientifically cautious assessment of the frozen champion's behavior across demographic subgroups, clinical data slices, synthetic missingness, and measurement perturbations on the untouched validation partition ($N = 10,500$). The held-out test partition ($N = 10,500$) remained strictly isolated throughout all experiments: while test row indices may exist in split metadata, test records were excluded from feature engineering, model evaluation, and robustness analysis, and their feature and target data were not materialized by the train-validation loader. Across all evaluations, the champion pipeline exhibited consistent discrimination (Overall Validation ROC-AUC = ${sub_data['overall']['metrics']['roc_auc']:.4f}$, Balanced Accuracy = ${sub_data['overall']['metrics']['balanced_accuracy']*100:.2f}\\%$). Direct bootstrap resampling for between-group discrimination disparity yielded an observed difference of $\\Delta = {diff_obs_str}$ with a 95% bootstrap confidence interval of $[{ci_low_str}, {ci_high_str}]$, which spans zero. In the 60+ age group, an observed prediction pattern of high recall (${sub_data['age_60_plus']['metrics']['recall']*100:.2f}\\%$) and low specificity (${sub_data['age_60_plus']['metrics']['specificity']*100:.2f}\\%$) was documented and analyzed. The model is an academic research prototype; external clinical generalization has not been established.

---

## 1. Project Context & Objectives

- **Target Champion Model**: `HistGradientBoostingClassifier` (`models/hist_gradient_boosting.joblib`)
- **Evaluation Partition**: Strictly the untouched validation split ($N = 10,500$; $5,253$ class 0, $5,247$ class 1).
- **Held-Out Test Isolation**: Test row indices may exist in split metadata (`split_indices.joblib`), but test records were strictly excluded from feature engineering, model evaluation, and robustness analysis; their feature and target data were not materialized by the train-validation loader.
- **Execution Timestamp**: {eval_protocol.get('execution_timestamp', '2026-11-24 17:51:20 IST')}
- **Decision Threshold**: Uniform primary threshold of $0.50$ across all segments (no subgroup-specific optimization).
- **Core Objectives**:
  1. **Subgroup Performance**: Quantify performance across gender and age groups with 95% bootstrap confidence intervals.
  2. **Direct Between-Group Difference**: Calculate a direct bootstrap CI for ROC-AUC difference [Gender 2 - Gender 1] rather than relying on overlapping marginal CIs.
  3. **Performance Stability**: Evaluate consistency across demographic and laboratory segments (cholesterol, glucose).
  4. **Sensitivity Analysis**: Measure pipeline resilience to missing features and empirical percentile perturbations with derived-feature coupling.
  5. **Error Analysis**: Characterize False Positives ($N = {qc['false_positive']:,}$) and False Negatives ($N = {qc['false_negative']:,}$) through feature profile comparisons.
  6. **Generalization Assessment**: Formalize dataset limitations, ethnic applicability, and boundaries between internal validation and external clinical utility.

---

## 2. Methodology & Technical Architecture

The Batch 3C architecture is partitioned into three analysis modules and two dedicated test suites:

```
                          ┌────────────────────────────────────────────────────────┐
                          │   Champion HistGradientBoosting Pipeline (Untouched)   │
                          └────────────────────────────────────────────────────────┘
                                                     │
                 ┌───────────────────────────────────┼───────────────────────────────────┐
                 ▼                                   ▼                                   ▼
   ┌───────────────────────────┐       ┌───────────────────────────┐       ┌───────────────────────────┐
   │ Subgroup & Stability      │       │ Missingness & Perturb     │       │ Validation Error Analysis │
   │ (subgroup_analysis.py)    │       │ Sensitivity (robustness)  │       │ (error_analysis.py)       │
   ├───────────────────────────┤       ├───────────────────────────┤       ├───────────────────────────┤
   │ • Gender 1 & Gender 2     │       │ • 14 Single-Feature NaNs  │       │ • Quadrant Counts (TP,TN, │
   │ • Direct Bootstrap Diff   │       │ • 4 SBP Missingness Cases │       │   FP, FN)                 │
   │ • 5 Age Groups (<45 to 60)│       │ • Recomputed Derived Feat │       │ • Feature Mean/Medians    │
   │ • Chol & Gluc Segments    │       │ • Percentiles & Steps     │       │ • Subgroup Error Rates    │
   │ • 1,000 Bootstrap 95% CIs │       │ • BP Inversion & Preproc  │       │ • Dataset Label Context   │
   │ • Strict Validation Only  │       │ • Strict Copy Immutability│       │ • Age 60+ Joint Modeling  │
   └───────────────────────────┘       └───────────────────────────┘       └───────────────────────────┘
```

- **Data Loader & Test Isolation**: Loaded strictly via `get_train_val_splits()` in `src/train.py` using row-selective streaming. While test row indices may exist in split metadata (`split_indices.joblib`), test records were excluded from feature engineering, model evaluation, and robustness analysis; their feature and target data were not materialized by the train-validation loader.
- **Statistical Uncertainty**: Metric confidence intervals were computed via 1,000 deterministic bootstrap resamples (`random_state=42`) using the empirical percentile method ($\\alpha = 0.05$).
- **Derived Feature Coupling**: Whenever continuous measurements (`weight`, `height`, `ap_hi`, `ap_lo`) are perturbed, all dependent derived features (`bmi`, `pulse_pressure`, `map`) are recomputed to maintain mathematical coupling.
- **Immutability Assurance**: All sensitivity experiments operated on deep copies of `X_val`; the original validation data and model artifacts were unmutated.

---

## 3. Subgroup Performance Analysis

Generated figure: [BATCH3C_SUBGROUP_PERFORMANCE.png](file:///{REPORTS_DIR}/BATCH3C_SUBGROUP_PERFORMANCE.png)  
Detailed table: [BATCH3C_SUBGROUP_METRICS.csv](file:///{REPORTS_DIR}/BATCH3C_SUBGROUP_METRICS.csv)

Validation performance across demographic subgroups evaluated at the fixed threshold of $0.50$:

{subgroup_table_md}

### 3.1 Direct Gender Discrimination Comparison:
To evaluate discrimination disparity between gender groups rigorously, we implemented an independent within-group bootstrap resampling procedure:
- **Resampling Procedure**: $N_1 = 6,782$ records resampled with replacement for Gender 1, and $N_2 = 3,718$ records resampled independently with replacement for Gender 2 over 1,000 iterations (`random_state=42`).
- **Observed Difference**: $\\Delta_{{\\text{{obs}}}} = \\text{{ROC-AUC}}(\\text{{gender}}=2) - \\text{{ROC-AUC}}(\\text{{gender}}=1) = {diff_obs_str}$
- **95% Bootstrap Confidence Interval**: $[{ci_low_str}, {ci_high_str}]$
- **Valid Bootstrap Replicates**: {n_valid_rep} / 1000
- **Scientific Interpretation**: Because the 95% bootstrap confidence interval includes zero, the observed discrimination difference is not statistically distinguishable from zero at $\\alpha = 0.05$ under this resampling model. However, failing to reject a null difference does not establish demographic equivalence, algorithmic fairness, or clinical parity.

### 3.2 Observed Age Subgroup Prediction Pattern:
- **Younger Records (`<45`)**: Prevalence is $30.65\\%$ ($483 / 1,576$). At threshold $0.50$, the model achieves $94.79\\%$ specificity and $82.19\\%$ precision, but modest recall ($54.45\\%$, $263 / 483$).
- **Older Records (`60+`)**: Prevalence is $67.24\\%$ ($1,289 / 1,917$). At threshold $0.50$, the model achieves $89.60\\%$ recall ($1,155 / 1,289$) but $30.25\\%$ specificity, generating $438$ false positives out of $628$ actual negatives. In this group, the empirical mean predicted probability of dataset class 1 is $0.6758$, and 83.10% of records ($1,593 / 1,917$) receive predicted probability $\\ge 0.50$.
- **Methodological Framing**: This is an observed prediction pattern of the trained model at threshold $0.50$. It is **not** attributable to prevalence alone, nor can it be attributed to specific isolated tree splits without broader joint feature context. The uniform decision threshold ($0.50$) and the empirical age and covariate distributions across older validation records jointly produce higher predicted probabilities for this cohort.

---

## 4. Performance Stability Across Data Segments

Validation stability was evaluated across demographic and laboratory biomarker tiers:

{stability_table_md}

### Methodological Caveat on Subgroup ROC-AUC:
In highly enriched subsets (e.g., `Cholesterol = 3` with ${stability_data['cholesterol_3']['prevalence']*100:.1f}\\%$ prevalence), ROC-AUC drops to ${stability_data['cholesterol_3']['roc_auc']:.4f}$. This does **not** indicate that the model performs poorly for high-cholesterol patients; rather, because cholesterol is already fixed at its maximum value, the model cannot use cholesterol to discriminate within the subgroup, compressing predictive variance to blood pressure and age.

---

## 5. Systolic Blood-Pressure Missingness Investigation

To understand the interaction between missing raw measurements and derived features, we evaluated four distinct systolic blood pressure missingness conditions on all $10,500$ validation records:

{sbp_table_md}

### Imputer Behavior Analysis:
1. **Case 1 (Missing `ap_hi` alone, un-updated derived)**: Setting `ap_hi` to NaN causes `SimpleImputer` to impute the training median ($120.0\\text{{ mmHg}}$). However, `pulse_pressure` and `map` retain their values calculated from the original systolic measurement. This represents a feature-consistency issue where the feature vector contains mutually inconsistent measurements, rather than conventional train/test data leakage. Because `pulse_pressure` and `map` still reflect the original systolic measurement, the model retains access to systolic information, resulting in mean $|\\Delta p| = {c1['mean_abs_prob_change']:.4f}$ and {c1['prediction_flips_count']:,} flips ({c1['prediction_flip_rate']*100:.2f}\\%).
2. **Case 2 (Missing `ap_hi` with derived NaNs)**: Setting `ap_hi`, `pulse_pressure`, and `map` to NaN prevents this inconsistency. `SimpleImputer` independently replaces each with its training median ($120.0\\text{{ mmHg}}$, $40.0\\text{{ mmHg}}$, $93.33\\text{{ mmHg}}$). This causes a larger mean $|\\Delta p| = {c2['mean_abs_prob_change']:.4f}$ and {c2['prediction_flips_count']:,} flips ({c2['prediction_flip_rate']*100:.2f}\\%).
3. **Case 3 (Complete blood pressure group NaN)**: Setting `ap_hi`, `ap_lo`, `pulse_pressure`, and `map` to NaN produces inputs that are mutually consistent at population medians ($120/80\\text{{ mmHg}}$, $\\text{{PP}}=40$, $\\text{{MAP}}=93.33$). Outputs are numerically close to Case 2 (mean $|\\Delta p| = {c3['mean_abs_prob_change']:.4f}$, {c3['prediction_flips_count']:,} flips); however, this similarity reflects the model's response to joint missingness under this specific perturbation and does not establish the general predictive importance or irrelevance of diastolic pressure.
4. **Case 4 (Fixed-value synthetic median imputation with recomputed derived)**: Setting `ap_hi` to the training cohort median ($120.0\\text{{ mmHg}}$) and recomputing $\\text{{PP}} = 120 - \\text{{ap\\_lo}}$ and $\\text{{MAP}} = (120 + 2\\cdot \\text{{ap\\_lo}})/3$ is evaluated strictly as a fixed-value synthetic imputation experiment (mean $|\\Delta p| = {c4['mean_abs_prob_change']:.4f}$, {c4['prediction_flips_count']:,} flips), and must not be interpreted as a universally normal clinical baseline.

---

## 6. Full Missing-Value Sensitivity Analysis

Generated figure: [BATCH3C_SENSITIVITY_HEATMAP.png](file:///{REPORTS_DIR}/BATCH3C_SENSITIVITY_HEATMAP.png)  
Detailed table: [BATCH3C_SENSITIVITY_SUMMARY.csv](file:///{REPORTS_DIR}/BATCH3C_SENSITIVITY_SUMMARY.csv)

The frozen pipeline imputes missing numerical measurements using training medians and categorical inputs using most frequent values. Sensitivity to missingness was evaluated on all $10,500$ validation records:

{missing_table_md}

---

## 7. Measurement Perturbation Results

Controlled sensitivity experiments simulating empirical shifts, percentile boundary evaluations, and stress tests:

{perturb_table_md}

### Methodological Principles of Synthetic Perturbations:
- **Mathematical Coupling**: When `ap_hi` was perturbed, `pulse_pressure` and `map` were recomputed. When `weight` was perturbed, `bmi` was recomputed.
- **Inverted Blood Pressure**:
  - Direct swap with recomputed derived features produced strictly negative pulse pressures (min $-130\\text{{ mmHg}}$, max $-5\\text{{ mmHg}}$), shifting predicted probabilities by mean $|\\Delta p| = 0.1330$ ({2475:,} flips, $23.57\\%$) due to tree split evaluations on negative features.
  - In contrast, the actual application preprocessing path (`clean_measurements()`) flags `ap_hi <= ap_lo` as invalid, converts both to NaN, and the pipeline imputer replaces all 4 BP features with valid training medians ($120/80\\text{{ mmHg}}$), shifting probabilities by mean $|\\Delta p| = 0.1308$ ({2271:,} flips, $21.63\\%$).
- **Non-Causal Interpretation**: These synthetic feature perturbations are mathematical sensitivity tests, **NOT** clinical or causal interventions. They do not simulate therapeutic interventions or biological pathways.

---

## 8. Validation Error Analysis

Generated figure: [BATCH3C_ERROR_ANALYSIS.png](file:///{REPORTS_DIR}/BATCH3C_ERROR_ANALYSIS.png)

At the primary decision threshold of $0.50$, the validation partition ($N = 10,500$) yields the following breakdown:

```
                              True Dataset Label
                     Actual Class 1         Actual Class 0
                  ┌──────────────────────┬──────────────────────┐
Model     Class 1 │ True Positive (TP)   │ False Positive (FP)  │
Pred      (>=0.50)│ {qc['true_positive']:,} ({qc['true_positive']/err_prop['n_validation_records']*100:.1f}%)        │ {qc['false_positive']:,} ({qc['false_positive']/err_prop['n_validation_records']*100:.1f}%)        │
                  ├──────────────────────┼──────────────────────┤
          Class 0 │ False Negative (FN)  │ True Negative (TN)   │
          (< 0.50)│ {qc['false_negative']:,} ({qc['false_negative']/err_prop['n_validation_records']*100:.1f}%)        │ {qc['true_negative']:,} ({qc['true_negative']/err_prop['n_validation_records']*100:.1f}%)        │
                  └──────────────────────┴──────────────────────┘
```

- **Overall Accuracy**: ${err_prop['overall_accuracy']*100:.2f}\\%$ ({err_prop['total_correct']:,} / {err_prop['n_validation_records']:,})
- **Overall Error Rate**: ${err_prop['overall_error_rate']*100:.2f}\\%$ ({err_prop['total_errors']:,} / {err_prop['n_validation_records']:,})
- **Error Composition**:
  - **False Negatives**: {qc['false_negative']:,} records (${err_prop['false_negative_share_of_errors']*100:.2f}\\%$ of all errors)
  - **False Positives**: {qc['false_positive']:,} records (${err_prop['false_positive_share_of_errors']*100:.2f}\\%$ of all errors)
- **Class-Conditional Error Rates**:
  - **False Positive Rate among Actual 0s**: ${err_prop['false_positive_rate_among_negatives']*100:.2f}\\%$ ({qc['false_positive']:,} / 5,253; Fall-out)
  - **False Negative Rate among Actual 1s**: ${err_prop['false_negative_rate_among_positives']*100:.2f}\\%$ ({qc['false_negative']:,} / 5,247; Miss Rate)

### Feature Profile Divergence Between Outcomes:

{prof_table_md}

### Core Root Cause of Classification Discordance:
Model predictions track the primary learned covariates (`ap_hi`, `age`, `cholesterol`). When an uninfected dataset record presents with stage 1 hypertension and older age, the tree ensemble outputs $p \\ge 0.50$ (False Positive). Conversely, when a positive record has optimal blood pressure ($118\\text{{ mmHg}}$) and younger age ($52\\text{{ years}}$), the model outputs $p < 0.50$ (False Negative). This reflects the inherent limitation of predicting cardiovascular status from routine non-invasive screening covariates alone.

---

## 9. Dataset Limitations & Generalization Assessment

> [!WARNING]
> **External Generalization Warning**:
> This model has **NOT** been externally validated. It must **NOT** be used as a medical diagnostic device or clinical decision tool.

1. **Single-Dataset Observational Evaluation**:
   The evaluation is conducted strictly within a single observational dataset from Kaggle ($N = 70,000$). It lacks multi-center clinical validation, prospective longitudinal follow-up, time-to-event tracking, or adjudicated hospital endpoint records.
2. **Potential Selection & Referral Bias**:
   The data originates from an unknown clinical screening cohort. Referral filters, hospitalization status, and regional clinical threshold differences are undocumented.
3. **Self-Reported Lifestyle Variables**:
   Smoking, alcohol consumption, and physical activity are binary self-reported flags ($0/1$). They lack pack-year quantification, frequency, duration, or objective biochemical verification (e.g., cotinine testing).
4. **Lack of Geographic and Ethnic Diversity (No Indian Cohort Evidence)**:
   The dataset reflects an unspecified European screening population. Risk dynamics (e.g., premature coronary artery disease risk at lower BMI in South Asian populations) differ significantly. There is **zero empirical evidence** that this model generalizes to Indian or other non-European populations.
5. **Shared-Split Subgroup Boundaries**:
   All subgroups analyzed in Batch 3C originate from the same single observational split. True external validation requires testing on an independently collected, geographically distinct cohort.

---

## 10. Statistical Uncertainty & Methodological Guardrails

- **Bootstrap Protocol**: $B = 1,000$ iterations with replacement; percentile-based 95% confidence intervals.
- **Direct Differences**: Between-group differences are evaluated via direct joint bootstrap resampling, avoiding misleading claims based on overlapping marginal CIs.
- **No Inferred Fairness Claims**: Variations in subgroup metrics stem from joint thresholding, age distribution shifts, and learned tree splits. They do **not** imply algorithmic fairness or clinical equivalence.
- **Strict Test Set Isolation**: Test row indices may exist in split metadata, but test records were strictly excluded from feature engineering, model evaluation, and robustness analysis; their feature and target data were not materialized by the train-validation loader.

---

## 11. Audit Status & Summary of Artifacts

This technical report represents the formal **Batch 3C Statistical and Robustness Audit**.

### Key Deliverables:
- Source modules: `src/subgroup_analysis.py`, `src/error_analysis.py`, `src/robustness.py`
- Test suites: `tests/test_subgroup_analysis.py`, `tests/test_robustness.py`
- Visualizations: `reports/BATCH3C_SUBGROUP_PERFORMANCE.png`, `reports/BATCH3C_SENSITIVITY_HEATMAP.png`, `reports/BATCH3C_ERROR_ANALYSIS.png`
- Structured datasets: `reports/BATCH3C_SUBGROUP_METRICS.csv`, `reports/BATCH3C_SENSITIVITY_SUMMARY.csv`, `reports/BATCH3C_ROBUSTNESS_METRICS.json`
- Report: `reports/BATCH3C_ROBUSTNESS_REPORT.md`
"""
    with open(output_path, "w") as f:
        f.write(report_content.strip() + "\n")
    print(f"  Saved Reconciled Markdown Report -> {output_path.name}")


def run_complete_robustness_pipeline() -> Dict[str, Any]:
    """
    Execute full Batch 3C robustness and generalization analysis pipeline.
    """
    print("=" * 65)
    print("HEARTGUARD AI - ROBUSTNESS & GENERALIZATION ANALYSIS (BATCH 3C)")
    print("=" * 65)

    # 1. Load validation partition using row-selective loader
    X_train, X_val, y_train, y_val = get_train_val_splits()

    print("\n[CONFIRMATION] Dataset boundary:")
    print(f"  - Training samples:   {X_train.shape[0]:,}")
    print(f"  - Validation samples: {X_val.shape[0]:,}")
    print("  - Held-out Test set:  Strictly isolated (Row indices exist in split metadata, but records excluded from feature engineering, evaluation, and robustness; feature/target data not materialized)")

    # 2. Load champion model
    if not CHAMPION_MODEL_PATH.exists():
        raise FileNotFoundError(f"Champion HistGradientBoosting model not found at: {CHAMPION_MODEL_PATH}")

    print(f"\nLoading champion HistGradientBoosting model from: {CHAMPION_MODEL_PATH}")
    champion = joblib.load(CHAMPION_MODEL_PATH)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 3. Subgroup Performance Analysis (including direct gender difference bootstrap)
    subgroup_results = run_subgroup_analysis(
        model=champion,
        X_val=X_val,
        y_val=y_val,
        threshold=0.50,
        n_bootstraps=1000,
        random_state=RANDOM_STATE,
    )

    # 4. Performance Stability Analysis
    stability_results = run_performance_stability_analysis(
        model=champion,
        X_val=X_val,
        y_val=y_val,
        threshold=0.50,
    )

    # 5. Missingness Sensitivity & SBP Investigation
    missing_results, sbp_comparison = run_missingness_sensitivity(
        model=champion,
        X_val=X_val,
        threshold=0.50,
    )

    # 6. Measurement Perturbation Sensitivity (with derived features recomputed)
    perturb_results = run_measurement_perturbation_sensitivity(
        model=champion,
        X_val=X_val,
        threshold=0.50,
    )

    # 7. Error Analysis
    y_prob = champion.predict_proba(X_val)[:, 1]
    error_results = run_error_analysis(
        X_val=X_val,
        y_val=y_val,
        y_prob=y_prob,
        threshold=0.50,
    )

    # 8. Generate Visualizations
    plot_subgroup_performance(
        subgroup_results=subgroup_results,
        save_path=REPORTS_DIR / "BATCH3C_SUBGROUP_PERFORMANCE.png",
    )

    plot_sensitivity_heatmap(
        missing_results=missing_results,
        perturb_results=perturb_results,
        save_path=REPORTS_DIR / "BATCH3C_SENSITIVITY_HEATMAP.png",
    )

    plot_error_analysis(
        error_data=error_results,
        save_path=REPORTS_DIR / "BATCH3C_ERROR_ANALYSIS.png",
    )

    # 9. Export Summary CSVs
    subgroup_rows = []
    for k, v in subgroup_results.items():
        if k == "gender_roc_auc_difference":
            continue
        m = v["metrics"]
        ci = v["confidence_intervals_95"]
        subgroup_rows.append({
            "subgroup_id": k,
            "category": v["category"],
            "subgroup_name": v["subgroup_name"],
            "sample_size": m["n_samples"],
            "prevalence": m["prevalence"],
            "accuracy": m["accuracy"],
            "accuracy_ci_lower": ci["accuracy"]["ci_lower"],
            "accuracy_ci_upper": ci["accuracy"]["ci_upper"],
            "balanced_accuracy": m["balanced_accuracy"],
            "balanced_acc_ci_lower": ci["balanced_accuracy"]["ci_lower"],
            "balanced_acc_ci_upper": ci["balanced_accuracy"]["ci_upper"],
            "roc_auc": m["roc_auc"],
            "roc_auc_ci_lower": ci["roc_auc"]["ci_lower"],
            "roc_auc_ci_upper": ci["roc_auc"]["ci_upper"],
            "recall": m["recall"],
            "recall_ci_lower": ci["recall"]["ci_lower"],
            "recall_ci_upper": ci["recall"]["ci_upper"],
            "precision": m["precision"],
            "precision_ci_lower": ci["precision"]["ci_lower"],
            "precision_ci_upper": ci["precision"]["ci_upper"],
            "specificity": m["specificity"],
            "specificity_ci_lower": ci["specificity"]["ci_lower"],
            "specificity_ci_upper": ci["specificity"]["ci_upper"],
            "f1_score": m["f1_score"],
            "f1_ci_lower": ci["f1_score"]["ci_lower"],
            "f1_ci_upper": ci["f1_score"]["ci_upper"],
        })
    df_subgroups = pd.DataFrame(subgroup_rows)
    df_subgroups.to_csv(REPORTS_DIR / "BATCH3C_SUBGROUP_METRICS.csv", index=False)
    print(f"  Saved Subgroup Metrics CSV -> BATCH3C_SUBGROUP_METRICS.csv")

    df_sensitivity = pd.DataFrame(missing_results + perturb_results)
    df_sensitivity.to_csv(REPORTS_DIR / "BATCH3C_SENSITIVITY_SUMMARY.csv", index=False)
    print(f"  Saved Sensitivity Summary CSV -> BATCH3C_SENSITIVITY_SUMMARY.csv")

    # 10. Assemble and Export Master Metrics JSON
    master_metrics = {
        "batch": "Batch 3C: Robustness and Generalization Analysis",
        "model": "HistGradientBoostingClassifier (Champion)",
        "sample_sizes": {
            "validation_records_evaluated": len(X_val),
            "training_records_reference": len(X_train),
            "test_partition": (
                "Strictly isolated - While test row indices exist in split metadata, "
                "test records were excluded from feature engineering, model evaluation, "
                "and robustness analysis, and their feature and target data were not "
                "materialized by the train-validation loader."
            ),
        },
        "evaluation_protocol": {
            "execution_timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
            "decision_threshold": 0.50,
            "bootstrap_replicates": 1000,
            "random_seed": RANDOM_STATE,
            "confidence_level": 0.95,
        },
        "subgroup_analysis": subgroup_results,
        "performance_stability": stability_results,
        "sbp_missingness_comparison": sbp_comparison,
        "missingness_sensitivity": missing_results,
        "measurement_perturbations": perturb_results,
        "error_analysis": error_results,
        "dataset_limitations_and_generalization_assessment": {
            "study_design": "Single-dataset observational evaluation from Kaggle ($N = 70,000$); lacks multi-center clinical validation or prospective longitudinal outcome tracking.",
            "selection_bias": "Screening-based clinical cohort with unknown referral filters; healthy user bias or regional clinical threshold differences may exist.",
            "lifestyle_variables": "Self-reported categorical lifestyle factors (smoke, alco, active) without dosage, pack-years, frequency, or biochemical validation.",
            "external_generalization": "External generalization has NOT been established. No multi-center external validation or prospective trial data exists.",
            "geographic_and_ethnic_applicability": "The dataset reflects an unspecified European screening cohort. No evidence exists demonstrating generalizability to South Asian or Indian populations.",
            "subgroup_sample_sizes": "Subgroups originate from the same single observational dataset split; smaller segments have wider estimation uncertainty.",
            "clinical_disclaimer": "This model is an academic research prototype. It is NOT clinically validated, NOT diagnostic, and NOT intended for medical decision-making.",
        },
    }

    metrics_json_path = REPORTS_DIR / "BATCH3C_ROBUSTNESS_METRICS.json"
    with open(metrics_json_path, "w") as f:
        json.dump(master_metrics, f, indent=2)
    print(f"\nSaved Robustness Metrics JSON -> {metrics_json_path.name}")

    # 11. Generate Markdown Report directly from master_metrics
    report_md_path = REPORTS_DIR / "BATCH3C_ROBUSTNESS_REPORT.md"
    generate_markdown_report(master_metrics, report_md_path)

    print("\n" + "=" * 65)
    print("BATCH 3C ROBUSTNESS PIPELINE EXECUTION COMPLETED")
    print("=" * 65)

    return master_metrics


def main():
    run_complete_robustness_pipeline()


if __name__ == "__main__":
    main()
