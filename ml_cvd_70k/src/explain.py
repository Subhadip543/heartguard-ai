"""
HeartGuard AI - Model Explainability & Interpretation (Batch 3B)

Executes the comprehensive explainability and interpretation framework for the
champion HistGradientBoostingClassifier on the cardiovascular disease dataset:
1. Validation-set Permutation Importance (ROC-AUC & Brier Score loss metrics).
2. Global SHAP Analysis (TreeExplainer, Beeswarm Summary, and Dependence Plots).
3. Mathematical Additivity & Reconstruction Verification.
4. Partial Dependence Plots (with correlation caveat documentation).
5. Deterministic Local Case Studies (True Positive, True Negative, False Positive, False Negative).
6. Export of figures, CSV rankings, individual case JSONs, and metrics report.

SAFETY & ISOLATION GUARANTEES:
- Strictly imports get_train_val_splits() from train.py.
- Test partition (N = 10,500) is NEVER loaded, constructed, or evaluated.
- Champion model artifact is strictly read-only and never modified.
- All metrics reflect statistical associations in the dataset, not clinical causality.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Headless matplotlib configuration
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
import shap
from sklearn.inspection import PartialDependenceDisplay, permutation_importance

# Add src to sys.path
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from explain_utils import (
    compute_shap_explanation,
    format_feature_names,
    prepare_pdp_dataframe,
    select_deterministic_cases,
    verify_shap_additivity,
)
from train import get_train_val_splits

# Constants and Paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
CASES_DIR = REPORTS_DIR / "individual_explanations"
RANDOM_STATE = 42


def run_permutation_importance(
    model: Any,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    n_repeats: int = 10,
    random_state: int = RANDOM_STATE,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Compute validation-set permutation importance for ROC-AUC and Brier Score.

    Methodological Clarifications:
    1. Independent permutation of correlated features (e.g., ap_hi with map or ap_lo)
       breaks their natural empirical relationships, forcing the model to evaluate
       unrealistic feature combinations. The large ROC-AUC decrease for ap_hi reflects
       strong model structural dependence on ap_hi under this permutation procedure,
       not proof of clinical dominance.
    2. scikit-learn uses 'neg_brier_score' (higher is better, maximum = 0.0).
       Permutation decreases neg_brier_score, which directly represents an INCREASE
       in squared prediction error. A larger Brier increase means greater deterioration
       in validation prediction error after permutation, NOT a greater need for calibration.
    3. This evaluation is conducted on the validation split (N = 10,500), NOT an
       out-of-fold cross-validation or final held-out test evaluation.
    """
    print("\n[STEP 1] Computing Validation-Set Permutation Importance...")
    print(f"  - Validation sample size: {len(X_val):,} records")
    print(f"  - Permutation repeats:    {n_repeats}")
    print(f"  - Evaluation protocol:    Validation-set permutation (NOT out-of-fold)")

    # 1. Permutation importance on ROC-AUC
    print("  Evaluating ROC-AUC loss...")
    roc_perm = permutation_importance(
        model,
        X_val,
        y_val,
        scoring="roc_auc",
        n_repeats=n_repeats,
        random_state=random_state,
        n_jobs=-1,
    )

    # 2. Permutation importance on Brier Score (neg_brier_score)
    print("  Evaluating Brier Score increase...")
    brier_perm = permutation_importance(
        model,
        X_val,
        y_val,
        scoring="neg_brier_score",
        n_repeats=n_repeats,
        random_state=random_state,
        n_jobs=-1,
    )

    features = list(X_val.columns)
    df_importance = pd.DataFrame(
        {
            "Feature": features,
            "ROC_AUC_Decrease_Mean": roc_perm.importances_mean,
            "ROC_AUC_Decrease_Std": roc_perm.importances_std,
            # Decrease in neg_brier_score equals increase in Brier error (prediction deterioration)
            "Brier_Score_Increase_Mean": brier_perm.importances_mean,
            "Brier_Score_Increase_Std": brier_perm.importances_std,
        }
    ).sort_values(by="ROC_AUC_Decrease_Mean", ascending=False).reset_index(drop=True)

    df_importance["Rank_Permutation_AUC"] = np.arange(1, len(df_importance) + 1)

    details = {
        "n_samples": len(X_val),
        "n_repeats": n_repeats,
        "evaluation_split": "Validation partition (N = 10,500)",
        "protocol": "Validation-set permutation importance",
        "top_feature_auc": df_importance.iloc[0]["Feature"],
        "top_feature_auc_drop": float(df_importance.iloc[0]["ROC_AUC_Decrease_Mean"]),
        "correlation_caveat": (
            "Independent permutation of correlated features breaks their natural empirical joint distributions; "
            "importance values reflect model sensitivity under this permutation procedure rather than clinical causation."
        ),
    }

    return df_importance, details


def run_shap_analysis(
    model: Any,
    X_val: pd.DataFrame,
) -> Tuple[shap.Explanation, shap.TreeExplainer, Dict[str, Any], pd.DataFrame]:
    """Compute exact SHAP explanations on validation data and verify mathematical additivity."""
    print("\n[STEP 2] Computing Global and Local SHAP Values (TreeExplainer)...")
    print(f"  - Validation sample size: {len(X_val):,} records")
    print(f"  - Explainer engine:       shap.TreeExplainer on HistGradientBoostingClassifier")
    print(f"  - Output margin:          Log-odds space (raw margin)")

    # Compute SHAP explanation
    shap_values, explainer, X_trans, clean_names = compute_shap_explanation(model, X_val)

    # Verify Additivity
    classifier = model.named_steps["classifier"]
    additivity_results = verify_shap_additivity(explainer, shap_values, classifier, X_trans)

    print(f"  [ADDITIVITY CHECK] Max diff in raw log-odds margin:  {additivity_results['max_diff_raw_margin']:.2e}")
    print(f"  [ADDITIVITY CHECK] Max diff in predicted probability: {additivity_results['max_diff_probability']:.2e}")
    print(f"  [ADDITIVITY CHECK] Exact additivity verified:        {additivity_results['is_additive']}")

    # Mean absolute SHAP per feature
    mean_abs_shap = np.mean(np.abs(shap_values.values), axis=0)
    df_shap_ranking = pd.DataFrame(
        {
            "Feature": clean_names,
            "Mean_Absolute_SHAP": mean_abs_shap,
        }
    ).sort_values(by="Mean_Absolute_SHAP", ascending=False).reset_index(drop=True)
    df_shap_ranking["Rank_SHAP"] = np.arange(1, len(df_shap_ranking) + 1)

    return shap_values, explainer, additivity_results, df_shap_ranking


def plot_global_importance_comparison(
    df_combined: pd.DataFrame,
    save_path: Path,
):
    """Plot side-by-side comparison of Permutation Importance (ROC-AUC drop) vs. Mean Absolute SHAP."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6), sharey=False)

    # 1. Permutation Importance (ROC-AUC)
    df_perm_sorted = df_combined.sort_values(by="ROC_AUC_Decrease_Mean", ascending=True)
    axes[0].barh(
        df_perm_sorted["Feature"],
        df_perm_sorted["ROC_AUC_Decrease_Mean"],
        xerr=df_perm_sorted["ROC_AUC_Decrease_Std"],
        color="#2b5c8f",
        edgecolor="#1c3b5e",
        alpha=0.85,
        capsize=3,
    )
    axes[0].set_title("Validation-Set Permutation Importance\n(Mean Decrease in ROC-AUC ± 1 Std)", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Mean Decrease in ROC-AUC", fontsize=10)
    axes[0].grid(axis="x", linestyle="--", alpha=0.5)

    # 2. Mean Absolute SHAP
    df_shap_sorted = df_combined.sort_values(by="Mean_Absolute_SHAP", ascending=True)
    axes[1].barh(
        df_shap_sorted["Feature"],
        df_shap_sorted["Mean_Absolute_SHAP"],
        color="#c0392b",
        edgecolor="#922b21",
        alpha=0.85,
    )
    axes[1].set_title("Global SHAP Importance\n(Mean Absolute SHAP Value in Log-Odds)", fontsize=11, fontweight="bold")
    axes[1].set_xlabel("Mean |SHAP Value| (Impact on Log-Odds)", fontsize=10)
    axes[1].grid(axis="x", linestyle="--", alpha=0.5)

    plt.suptitle("HeartGuard AI - Global Feature Importance Comparison (Validation Split, N=10,500)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved Global Importance comparison figure -> {save_path}")


def plot_shap_summary(
    shap_values: shap.Explanation,
    save_path: Path,
):
    """Generate and save SHAP Beeswarm Summary Plot."""
    fig = plt.figure(figsize=(10, 6))
    shap.plots.beeswarm(shap_values, show=False, max_display=14)
    plt.title("HeartGuard AI - Global SHAP Beeswarm Summary Plot (N=10,500)", fontsize=12, fontweight="bold", pad=12)
    plt.xlabel("SHAP Value (Impact on Log-Odds Prediction)", fontsize=10)
    plt.tight_layout()
    plt.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved SHAP Beeswarm summary figure -> {save_path}")


def plot_shap_dependence(
    shap_values: shap.Explanation,
    top_features: List[str],
    save_path: Path,
):
    """Generate a 2x2 grid of SHAP dependence plots for top predictive features."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.flatten()

    for idx, feature_name in enumerate(top_features[:4]):
        plt.sca(axes[idx])
        shap.plots.scatter(shap_values[:, feature_name], color=shap_values, show=False, ax=axes[idx])
        axes[idx].set_title(f"SHAP Dependence: {feature_name}", fontsize=11, fontweight="bold")
        axes[idx].set_ylabel("SHAP Value (Log-Odds Impact)", fontsize=9)
        axes[idx].grid(True, linestyle="--", alpha=0.4)

    plt.suptitle("HeartGuard AI - SHAP Feature Dependence Plots (Top 4 Predictors)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved SHAP Dependence multi-panel figure -> {save_path}")


def plot_partial_dependence(
    model: Any,
    X_train: pd.DataFrame,
    features: List[str],
    save_path: Path,
):
    """
    Generate Partial Dependence Plots (PDP) for non-coupled features.

    Methodological Notes & Boundary Safeguards:
    1. ap_hi, ap_lo, pulse_pressure, map, weight, and bmi are deliberately excluded from PDP analysis
       because they are mathematically coupled (pulse_pressure = ap_hi - ap_lo; map = (ap_hi + 2*ap_lo)/3;
       bmi = weight / (height/100)^2). Evaluating them on a synthetic grid forces the model to evaluate
       physiologically and mathematically impossible combinations.
    2. age is evaluated as a continuous feature across its observed empirical range.
    3. cholesterol is evaluated as a genuine discrete categorical variable across observed categories [1, 2, 3],
       preventing non-existent fractional grid points.
    4. Even after excluding mathematically coupled features, age and cholesterol may still be correlated with other
       features. Consequently, PDP can evaluate combinations that are uncommon in the observed population.
    5. PDPs are marginal model responses holding other features fixed, NOT causal or clinical intervention simulations.
    """
    print("\n[STEP 3] Computing Partial Dependence Plots (PDP)...")
    print("  - Feature sample source: Training partition (N = 49,000, 2,000-subsample grid)")
    print("  - Response method:       predict_proba (marginal predicted probability)")
    print("  - Features evaluated:    ", features)

    # Subsample training data for fast, accurate grid evaluation
    X_sub = X_train.sample(n=min(2000, len(X_train)), random_state=RANDOM_STATE)

    fig, axes = plt.subplots(1, len(features), figsize=(12, 5))
    if len(features) == 1:
        axes = [axes]

    PartialDependenceDisplay.from_estimator(
        model,
        X_sub,
        features=features,
        categorical_features=["cholesterol"] if "cholesterol" in features else None,
        response_method="predict_proba",
        grid_resolution=40,
        n_jobs=-1,
        ax=axes,
        line_kw={"color": "#1b4f72", "linewidth": 2.2},
    )

    plt.suptitle(
        "HeartGuard AI - Marginal Partial Dependence Analysis (Predicted CVD Probability)\n"
        "[Marginal model response holding other features fixed; not a causal or clinical intervention simulation]",
        fontsize=11,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved Partial Dependence Plot figure -> {save_path}")


def export_individual_case_studies(
    model: Any,
    shap_values: shap.Explanation,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    y_prob: np.ndarray,
    output_dir: Path,
) -> List[Dict[str, Any]]:
    """
    Generate and export 4 deterministic validation case studies (TP, TN, FP, FN).

    Each case study exports:
    1. High-resolution SHAP Waterfall Plot (.png) in log-odds margin space.
    2. Comprehensive JSON attribution report (.json) mapping contributions to probabilities.
    """
    print("\n[STEP 4] Generating Deterministic Individual Case Studies (TP, TN, FP, FN)...")
    output_dir.mkdir(parents=True, exist_ok=True)

    cases_meta = select_deterministic_cases(y_val, y_prob, threshold=0.50)
    exported_cases = []

    case_keys = [
        ("true_positive", "case_1_true_positive"),
        ("true_negative", "case_2_true_negative"),
        ("false_positive", "case_3_false_positive"),
        ("false_negative", "case_4_false_negative"),
    ]

    for key, filename_prefix in case_keys:
        meta = cases_meta[key]
        offset = meta["row_offset"]
        orig_idx = meta["original_index"]

        # Extract individual SHAP explanation
        case_shap = shap_values[offset]
        base_val_log_odds = float(case_shap.base_values)
        total_shap_log_odds = float(np.sum(case_shap.values))
        reconstructed_raw = base_val_log_odds + total_shap_log_odds
        reconstructed_prob = float(expit(reconstructed_raw))
        actual_model_prob = float(y_prob[offset])

        # 1. Generate and save SHAP waterfall plot
        fig = plt.figure(figsize=(9, 6))
        shap.plots.waterfall(case_shap, max_display=10, show=False)
        plt.title(
            f"Local Explanation: {meta['case_type']}\n"
            f"Record ID (Row Index): {orig_idx} | True Label: {meta['y_true']} | Predicted Prob: {actual_model_prob:.1%}",
            fontsize=11,
            fontweight="bold",
            pad=10,
        )
        plt.tight_layout()
        plot_path = output_dir / f"{filename_prefix}.png"
        plt.savefig(plot_path, dpi=300, bbox_inches="tight")
        plt.close()

        # 2. Compile per-feature attributions
        feature_attributions = []
        for feat_name, raw_val, shap_val in zip(case_shap.feature_names, case_shap.data, case_shap.values):
            feature_attributions.append(
                {
                    "feature": str(feat_name),
                    "feature_value": float(raw_val) if np.isfinite(raw_val) else None,
                    "shap_value_log_odds": round(float(shap_val), 5),
                    "direction": "model_output_increasing" if shap_val > 0 else "model_output_decreasing",
                }
            )

        # Sort attributions by absolute impact
        feature_attributions.sort(key=lambda x: abs(x["shap_value_log_odds"]), reverse=True)

        if key == "false_positive":
            dataset_context = (
                "A false positive indicates the model predicted the positive class for a record whose actual dataset "
                "label is cardio=0. It reflects the model's reliance on common positive-contributing covariates "
                "rather than latent disease detection."
            )
        elif key == "false_negative":
            dataset_context = (
                "A false negative indicates the model predicted the negative class for a record whose actual dataset "
                "label is cardio=1. It reflects the model's reliance on common negative model-output contributions "
                "(e.g. low SBP, young age) in this dataset rather than ruling out disease."
            )
        elif key == "true_positive":
            dataset_context = (
                "A true positive indicates agreement between the model prediction (p >= 0.50) and dataset ground truth "
                "label cardio=1, driven by aligned positive model-output contributions."
            )
        else:
            dataset_context = (
                "A true negative indicates agreement between the model prediction (p < 0.50) and dataset ground truth "
                "label cardio=0, driven by aligned negative model-output contributions."
            )

        case_report = {
            "case_identifier": key,
            "case_description": meta["case_type"],
            "selection_rationale": meta["selection_rationale"],
            "dataset_reference": {
                "original_row_index": orig_idx,
                "validation_row_offset": offset,
            },
            "model_predictions": {
                "true_class_label": int(meta["y_true"]),
                "predicted_class_threshold_050": int(meta["y_pred"]),
                "predicted_probability": round(actual_model_prob, 5),
                "reconstructed_probability": round(reconstructed_prob, 5),
                "decision_function_log_odds": round(reconstructed_raw, 5),
                "base_value_log_odds": round(base_val_log_odds, 5),
                "base_value_probability": round(float(expit(base_val_log_odds)), 5),
            },
            "top_model_output_increasing_features": [f for f in feature_attributions if f["direction"] == "model_output_increasing"][:3],
            "top_model_output_decreasing_features": [f for f in feature_attributions if f["direction"] == "model_output_decreasing"][:3],
            "all_feature_attributions": feature_attributions,
            "limitations_and_interpretation": {
                "attribution_space": "SHAP values represent additive feature contributions to model output in log-odds space, not linear probability increments.",
                "dataset_label_context": dataset_context,
                "causal_disclaimer": "These values quantify model feature importance for this dataset label and do NOT represent biological causation, clinical risk validation, or medical diagnosis.",
                "correlation_disclaimer": "Shared attribution between correlated features (e.g., ap_hi and map) reflects tree splitting choices in the trained ensemble.",
            },
        }

        json_path = output_dir / f"{filename_prefix}.json"
        with open(json_path, "w") as f:
            json.dump(case_report, f, indent=2)

        exported_cases.append(case_report)
        print(f"  Exported {key} case study -> {plot_path.name} & {json_path.name}")

    return exported_cases


def run_explainability_pipeline() -> Dict[str, Any]:
    """Execute complete explainability pipeline and export all reports."""
    print("=" * 65)
    print("HEARTGUARD AI - MODEL EXPLAINABILITY & INTERPRETATION (BATCH 3B)")
    print("=" * 65)

    # 1. Load data splits strictly using get_train_val_splits()
    X_train, X_val, y_train, y_val = get_train_val_splits()

    print("\n[CONFIRMATION] Dataset boundary:")
    print(f"  - Training samples:   {X_train.shape[0]:,}")
    print(f"  - Validation samples: {X_val.shape[0]:,}")
    print("  - Held-out Test set:  Quarantined (Never loaded into DataFrame, never evaluated)")

    # 2. Load champion model
    model_path = MODELS_DIR / "hist_gradient_boosting.joblib"
    if not model_path.exists():
        raise FileNotFoundError(f"Champion HistGradientBoosting model not found at: {model_path}")

    print(f"\nLoading champion HistGradientBoosting model from: {model_path}")
    model = joblib.load(model_path)

    # Pre-compute validation probabilities
    y_prob = model.predict_proba(X_val)[:, 1]

    # 3. Permutation Importance
    df_perm, perm_details = run_permutation_importance(model, X_val, y_val, n_repeats=10)

    # 4. SHAP Analysis
    shap_values, explainer, additivity_results, df_shap = run_shap_analysis(model, X_val)

    # Combine global importance metrics
    df_combined = pd.merge(df_perm, df_shap, on="Feature", how="inner")
    df_combined = df_combined.sort_values(by="ROC_AUC_Decrease_Mean", ascending=False).reset_index(drop=True)

    # Export Global Importance CSV
    csv_path = REPORTS_DIR / "BATCH3B_GLOBAL_IMPORTANCE.csv"
    df_combined.to_csv(csv_path, index=False)
    print(f"\nSaved Global Importance ranking CSV -> {csv_path}")

    # 5. Generate Figures
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    plot_global_importance_comparison(df_combined, REPORTS_DIR / "BATCH3B_GLOBAL_IMPORTANCE.png")
    plot_shap_summary(shap_values, REPORTS_DIR / "BATCH3B_SHAP_SUMMARY.png")

    top_features = list(df_combined["Feature"].values)
    plot_shap_dependence(shap_values, top_features, REPORTS_DIR / "BATCH3B_SHAP_DEPENDENCE.png")

    # Partial Dependence on non-collinear features (continuous age, categorical cholesterol)
    plot_partial_dependence(model, X_train, ["age", "cholesterol"], REPORTS_DIR / "BATCH3B_PARTIAL_DEPENDENCE.png")

    # 6. Individual Case Studies
    cases = export_individual_case_studies(model, shap_values, X_val, y_val, y_prob, CASES_DIR)

    # 7. Summary JSON Report
    metrics_summary = {
        "batch": "Batch 3B: Model Explainability & Interpretation",
        "model": "HistGradientBoostingClassifier (Champion)",
        "sample_sizes": {
            "validation_samples_explained": len(X_val),
            "training_samples_reference": len(X_train),
            "test_partition": "Strictly quarantined - Never loaded, constructed, or evaluated",
        },
        "explainability_methods": {
            "permutation_importance": {
                "evaluation_split": "Validation partition (N = 10,500)",
                "n_repeats": 10,
                "scoring_metrics": [
                    "roc_auc (drop in discrimination)",
                    "neg_brier_score (reported as Brier Score Increase, measuring prediction error deterioration)",
                ],
                "protocol": "Validation-set permutation importance (NOT out-of-fold, NOT test set)",
                "correlation_limitation": (
                    "Independent permutation breaks natural feature correlations. Importance reflects model structural "
                    "dependence under this permutation procedure rather than clinical dominance."
                ),
            },
            "shap_analysis": {
                "explainer": "shap.TreeExplainer",
                "attribution_space": "Log-odds margin space",
                "additivity_verified": additivity_results["is_additive"],
                "max_diff_raw_margin": additivity_results["max_diff_raw_margin"],
                "max_diff_probability": additivity_results["max_diff_probability"],
                "base_value_log_odds": additivity_results["base_value_log_odds"],
                "base_value_probability": additivity_results["base_value_probability"],
            },
            "partial_dependence": {
                "features_evaluated": ["age", "cholesterol"],
                "categorical_features": ["cholesterol (evaluated strictly on discrete categories [1, 2, 3])"],
                "sample_size": 2000,
                "methodological_caveat": (
                    "PDP represents marginal model response holding other features fixed, NOT causal or clinical "
                    "intervention simulations. Collinear and mathematically coupled features (ap_hi, ap_lo, map, "
                    "bmi, pulse_pressure, weight) are excluded to prevent evaluation of physiologically implausible synthetic data. "
                    "Even after excluding coupled features, age and cholesterol may still correlate with other features; "
                    "PDP can evaluate combinations that are uncommon in the observed population."
                ),
            },
        },
        "top_features_by_roc_auc_drop": [
            {
                "rank": int(row["Rank_Permutation_AUC"]),
                "feature": str(row["Feature"]),
                "roc_auc_decrease_mean": round(float(row["ROC_AUC_Decrease_Mean"]), 5),
                "roc_auc_decrease_std": round(float(row["ROC_AUC_Decrease_Std"]), 5),
                "brier_score_increase_mean": round(float(row["Brier_Score_Increase_Mean"]), 5),
                "mean_abs_shap": round(float(row["Mean_Absolute_SHAP"]), 5),
            }
            for _, row in df_combined.head(5).iterrows()
        ],
        "deterministic_cases_selected": [
            {
                "case": c["case_identifier"],
                "original_index": c["dataset_reference"]["original_row_index"],
                "true_label": c["model_predictions"]["true_class_label"],
                "predicted_prob": c["model_predictions"]["predicted_probability"],
            }
            for c in cases
        ],
        "clinical_and_causal_disclaimer": (
            "Model explainability analyses describe statistical associations within the trained "
            "HistGradientBoosting tree ensemble on the Kaggle Cardiovascular Disease dataset. "
            "Attribution values and partial dependence plots do NOT represent biological causation, "
            "mechanistic physiological effects, or clinical diagnostic determinations."
        ),
    }

    json_path = REPORTS_DIR / "BATCH3B_EXPLAINABILITY_METRICS.json"
    with open(json_path, "w") as f:
        json.dump(metrics_summary, f, indent=2)
    print(f"\nSaved Explainability Metrics JSON -> {json_path}")

    print("\n" + "=" * 65)
    print("BATCH 3B EXPLAINABILITY PIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 65)
    return metrics_summary


def main():
    run_explainability_pipeline()


if __name__ == "__main__":
    main()
