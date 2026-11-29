"""
HeartGuard AI - Explainability Utilities (Batch 3B)

Utility functions supporting model explainability and interpretation:
- Feature name standardization and mapping.
- SHAP TreeExplainer calculation and additivity verification.
- Partial Dependence DataFrame type normalization.
- Deterministic case-study selection for individual explanations.
"""

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.pipeline import Pipeline
import shap


# Clean mapping for pipeline output feature names
FEATURE_NAME_MAP: Dict[str, str] = {
    "num__age": "age",
    "num__height": "height",
    "num__weight": "weight",
    "num__ap_hi": "ap_hi",
    "num__ap_lo": "ap_lo",
    "num__bmi": "bmi",
    "num__pulse_pressure": "pulse_pressure",
    "num__map": "map",
    "num__cholesterol": "cholesterol",
    "num__gluc": "gluc",
    "num__smoke": "smoke",
    "num__alco": "alco",
    "num__active": "active",
    "cat__gender_2": "gender (male=1)",
}


def clean_feature_name(raw_name: str) -> str:
    """Map raw preprocessor output feature name to human-readable feature name."""
    if raw_name in FEATURE_NAME_MAP:
        return FEATURE_NAME_MAP[raw_name]
    # Fallback stripping
    return raw_name.replace("num__", "").replace("cat__", "")


def format_feature_names(feature_names_out: List[str]) -> List[str]:
    """Map a list of raw preprocessor feature names to clean names."""
    return [clean_feature_name(name) for name in feature_names_out]


def compute_shap_explanation(
    pipeline: Pipeline,
    X: pd.DataFrame,
) -> Tuple[shap.Explanation, shap.TreeExplainer, np.ndarray, List[str]]:
    """
    Compute exact SHAP values for the champion Pipeline using TreeExplainer.

    Parameters
    ----------
    pipeline : Pipeline
        Trained pipeline with 'preprocessor' and 'classifier' steps.
    X : pd.DataFrame
        Input feature dataframe.

    Returns
    -------
    shap_values : shap.Explanation
        SHAP Explanation object containing values, base values, data, and clean feature names.
    explainer : shap.TreeExplainer
        Fitted TreeExplainer instance.
    X_trans : np.ndarray
        Transformed feature matrix.
    clean_names : List[str]
        Human-readable feature names corresponding to columns of X_trans.
    """
    if "preprocessor" not in pipeline.named_steps or "classifier" not in pipeline.named_steps:
        raise ValueError("Pipeline must contain 'preprocessor' and 'classifier' named steps.")

    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]

    # Transform inputs through ColumnTransformer
    X_trans = preprocessor.transform(X)
    raw_feature_names = list(preprocessor.get_feature_names_out())
    clean_names = format_feature_names(raw_feature_names)

    # Initialize TreeExplainer on the tree ensemble
    explainer = shap.TreeExplainer(classifier)
    shap_values = explainer(X_trans)

    # Attach human-readable feature names and data
    shap_values.feature_names = clean_names
    shap_values.data = X_trans

    return shap_values, explainer, X_trans, clean_names


def verify_shap_additivity(
    explainer: shap.TreeExplainer,
    shap_values: shap.Explanation,
    classifier: Any,
    X_trans: np.ndarray,
    atol: float = 1e-5,
) -> Dict[str, Any]:
    """
    Rigorously verify the mathematical additivity / reconstruction property of SHAP values.

    For binary classification in log-odds margin space:
        raw_pred = base_value + sum(shap_values)
    And for predicted probabilities:
        prob_pred = sigmoid(raw_pred) = sigmoid(base_value + sum(shap_values))

    Parameters
    ----------
    explainer : shap.TreeExplainer
        Fitted TreeExplainer.
    shap_values : shap.Explanation
        Computed SHAP values.
    classifier : Any
        Underlying estimator with decision_function and predict_proba.
    X_trans : np.ndarray
        Transformed feature matrix.
    atol : float
        Absolute tolerance for equality assertion.

    Returns
    -------
    verification_results : Dict[str, Any]
        Maximum differences in margin and probability, and boolean status flags.
    """
    raw_pred = classifier.decision_function(X_trans)
    base_val = (
        explainer.expected_value[0]
        if isinstance(explainer.expected_value, (list, np.ndarray))
        else explainer.expected_value
    )

    reconstructed_raw = base_val + np.sum(shap_values.values, axis=1)
    max_diff_raw = float(np.max(np.abs(raw_pred - reconstructed_raw)))

    prob_pred = classifier.predict_proba(X_trans)[:, 1]
    reconstructed_prob = expit(reconstructed_raw)
    max_diff_prob = float(np.max(np.abs(prob_pred - reconstructed_prob)))

    is_additive = bool(max_diff_raw <= atol and max_diff_prob <= atol)

    return {
        "is_additive": is_additive,
        "max_diff_raw_margin": max_diff_raw,
        "max_diff_probability": max_diff_prob,
        "tolerance": atol,
        "base_value_log_odds": float(base_val),
        "base_value_probability": float(expit(base_val)),
    }


def prepare_pdp_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cast integer columns to float64 to prevent scikit-learn 1.9+ Partial Dependence errors.

    Scikit-learn 1.9 requires numerical features in PDP to be floating-point
    to avoid implicit rounding issues with NumPy grid evaluations.
    """
    df_float = df.copy()
    int_cols = ["cholesterol", "gluc", "smoke", "alco", "active", "gender"]
    for col in int_cols:
        if col in df_float.columns:
            df_float[col] = df_float[col].astype(float)
    return df_float


def select_deterministic_cases(
    y_true: pd.Series,
    y_prob: np.ndarray,
    threshold: float = 0.50,
) -> Dict[str, Dict[str, Any]]:
    """
    Deterministically select 4 canonical validation case studies (TP, TN, FP, FN).

    Selection Criteria:
    - True Positive (TP): y_true=1, y_pred=1, sorted by highest predicted probability (most confident TP).
    - True Negative (TN): y_true=0, y_pred=0, sorted by lowest predicted probability (most confident TN).
    - False Positive (FP): y_true=0, y_pred=1, sorted by highest predicted probability among non-CVD (discordant case).
    - False Negative (FN): y_true=1, y_pred=0, sorted by lowest predicted probability among CVD (missed case).

    Parameters
    ----------
    y_true : pd.Series
        Ground truth binary target series (indexed by original dataset row index).
    y_prob : np.ndarray
        Predicted probabilities for class 1.
    threshold : float
        Decision threshold (default: 0.50).

    Returns
    -------
    cases : Dict[str, Dict[str, Any]]
        Details and original indices for each selected case.
    """
    indices = y_true.index.to_numpy()
    y_pred = (y_prob >= threshold).astype(int)

    df_eval = pd.DataFrame(
        {
            "original_index": indices,
            "y_true": y_true.values,
            "y_prob": y_prob,
            "y_pred": y_pred,
            "row_offset": np.arange(len(y_true)),
        }
    )

    # 1. True Positive: y_true == 1 and y_pred == 1, highest y_prob
    tp_candidates = df_eval[(df_eval["y_true"] == 1) & (df_eval["y_pred"] == 1)].sort_values(
        by="y_prob", ascending=False
    )
    tp_row = tp_candidates.iloc[0]

    # 2. True Negative: y_true == 0 and y_pred == 0, lowest y_prob
    tn_candidates = df_eval[(df_eval["y_true"] == 0) & (df_eval["y_pred"] == 0)].sort_values(
        by="y_prob", ascending=True
    )
    tn_row = tn_candidates.iloc[0]

    # 3. False Positive: y_true == 0 and y_pred == 1, highest y_prob
    fp_candidates = df_eval[(df_eval["y_true"] == 0) & (df_eval["y_pred"] == 1)].sort_values(
        by="y_prob", ascending=False
    )
    fp_row = fp_candidates.iloc[0]

    # 4. False Negative: y_true == 1 and y_pred == 0, lowest y_prob
    fn_candidates = df_eval[(df_eval["y_true"] == 1) & (df_eval["y_pred"] == 0)].sort_values(
        by="y_prob", ascending=True
    )
    fn_row = fn_candidates.iloc[0]

    return {
        "true_positive": {
            "case_type": "True Positive (Class 1 Agreement at Threshold 0.50)",
            "original_index": int(tp_row["original_index"]),
            "row_offset": int(tp_row["row_offset"]),
            "y_true": int(tp_row["y_true"]),
            "y_pred": int(tp_row["y_pred"]),
            "y_prob": float(tp_row["y_prob"]),
            "selection_rationale": "Highest predicted probability for positive class among records with actual dataset label cardio=1.",
        },
        "true_negative": {
            "case_type": "True Negative (Class 0 Agreement at Threshold 0.50)",
            "original_index": int(tn_row["original_index"]),
            "row_offset": int(tn_row["row_offset"]),
            "y_true": int(tn_row["y_true"]),
            "y_pred": int(tn_row["y_pred"]),
            "y_prob": float(tn_row["y_prob"]),
            "selection_rationale": "Lowest predicted probability for positive class among records with actual dataset label cardio=0.",
        },
        "false_positive": {
            "case_type": "False Positive (Class 1 Prediction for Actual Class 0)",
            "original_index": int(fp_row["original_index"]),
            "row_offset": int(fp_row["row_offset"]),
            "y_true": int(fp_row["y_true"]),
            "y_pred": int(fp_row["y_pred"]),
            "y_prob": float(fp_row["y_prob"]),
            "selection_rationale": "Highest predicted probability for positive class among records with actual dataset label cardio=0 (model prediction diverges from dataset ground truth).",
        },
        "false_negative": {
            "case_type": "False Negative (Class 0 Prediction for Actual Class 1)",
            "original_index": int(fn_row["original_index"]),
            "row_offset": int(fn_row["row_offset"]),
            "y_true": int(fn_row["y_true"]),
            "y_pred": int(fn_row["y_pred"]),
            "y_prob": float(fn_row["y_prob"]),
            "selection_rationale": "Lowest predicted probability for positive class among records with actual dataset label cardio=1 (model prediction diverges from dataset ground truth).",
        },
    }
