# HeartGuard AI — Comprehensive ML Code Review Report

**Reviewer Role**: Senior Machine Learning Engineer & Code Reviewer  
**Project**: HeartGuard AI (CVD Prediction — 70,000 Records Benchmark)  
**Scope**: All source code under `ml_cvd_70k/src/`  
**Date**: November 2026  
**Status**: Completed  

---

## 1. Executive Summary

A comprehensive source code review was conducted across all Python modules comprising the `ml_cvd_70k` pipeline. The codebase demonstrates high engineering standards for an academic machine learning project:
- Data splitting strictly isolates training ($70\%$), validation ($15\%$), and testing ($15\%$) partitions with deterministic seeding (`random_state=42`).
- Transformers (imputers, scalers, encoders) and models are encapsulated within `scikit-learn` Pipelines, ensuring that statistics are fitted exclusively on training data with zero leakage into validation or testing sets.
- Code avoids hardcoded absolute machine paths, employing `pathlib.Path(__file__).resolve()` throughout.
- The held-out test partition ($N = 10,500$) is preserved intact with zero access by fitting, tuning, threshold evaluation, or metric selection scripts.

A few minor architectural weaknesses, warning triggers, and portability improvements were identified and addressed during this review. No critical data leakage or fatal computational bugs were found.

---

## 2. File-by-File Review

### 2.1 `src/data_validation.py`

- **Purpose**: Validates the raw CSV dataset structure, column schema, allowed categorical values, missing records, duplicate primary keys, and physiological boundaries before model ingestion.
- **Strengths**:
  - Implements clear dictionary-based value checking (`ALLOWED_VALUES`).
  - Separates schema validation (which aborts early if columns are missing or unexpected) from data value checks.
  - Returns boolean pass/fail status while aggregating all detected issues for clear console logging.
  - Functional design allows unit testing on synthetic in-memory DataFrames without reading disk.
- **Weaknesses / Observations**:
  - `main()` reads `DATA_PATH` directly rather than accepting a parameter; however, `validate_dataset(df)` accepts any DataFrame.
  - Target values are checked both in section 4 (`ALLOWED_VALUES`) and displayed in section 6.
- **Severity**: Low.
- **Status**: Verified & Clean.

### 2.2 `src/preprocessing.py`

- **Purpose**: Cleans raw clinical measurements (height, weight, systolic blood pressure, diastolic blood pressure, and their mutual relationship) by converting implausible outliers into missing values (`NaN`) rather than deleting records.
- **Strengths**:
  - Preserves full sample size ($70,000$ rows) and target class balance ($50.0\% / 50.0\%$).
  - Operates on an explicit `.copy()` to ensure original DataFrames are immutable.
  - Implements clinical plausibility rules:
    - Height: $120 \le \text{height} \le 220\text{ cm}$
    - Weight: $30 \le \text{weight} \le 250\text{ kg}$
    - Systolic BP: $70 \le \text{ap\_hi} \le 250\text{ mmHg}$
    - Diastolic BP: $40 \le \text{ap\_lo} \le 150\text{ mmHg}$
    - Pulse pressure consistency: $\text{ap\_hi} > \text{ap\_lo}$ (if inverted or equal, both readings invalidated).
  - Explicitly strips `id` from predictive features.
- **Weaknesses / Observations**:
  - `prepare_dataset()` retains quality audit boolean flags (`height_invalid`, etc.) in its returned `X`. Downstream feature engineering explicitly filters these out via `BASE_FEATURES`, but keeping them in `X` could risk leakage if a downstream script skipped that filter.
- **Correction Applied**: Documented the strict dependency that `feature_engineering.create_features()` strips audit flags via `BASE_FEATURES`. Added `sys.path` resilience to avoid import issues.
- **Severity**: Low (safeguarded by `feature_engineering.py`).

### 2.3 `src/feature_engineering.py`

- **Purpose**: Computes derived clinical indicators (`bmi`, `pulse_pressure`, `map`) and restricts model input strictly to the 14 predictive features.
- **Strengths**:
  - Whitelists only the 11 baseline features plus 3 derived features (`BASE_FEATURES`). Audit flags and `id` are excluded.
  - Mathematical calculations align with standard medical definitions:
    $$\text{BMI} = \frac{\text{weight (kg)}}{(\text{height (m)})^2}$$
    $$\text{Pulse Pressure} = \text{ap\_hi} - \text{ap\_lo}$$
    $$\text{MAP} \approx \frac{\text{ap\_hi} + 2 \cdot \text{ap\_lo}}{3}$$
  - Missing values from invalid measurements propagate naturally into `NaN` in derived features, which are then imputed within the downstream scikit-learn pipeline.
- **Weaknesses / Observations**:
  - Originally used relative import `from preprocessing import prepare_dataset` without dynamically ensuring `src/` is in `sys.path`. When imported from a test runner or parent directory, this could raise `ModuleNotFoundError`.
- **Correction Applied**: Added `SRC_DIR = Path(__file__).resolve().parent; sys.path.insert(0, str(SRC_DIR))` at top of file.
- **Severity**: Medium (portability fix).

### 2.4 `src/train.py`

- **Purpose**: Partitions the engineered data into stratified train/val/test splits, builds scikit-learn Pipelines with median imputation and scaling/encoding, fits baseline Logistic Regression and Random Forest models, and saves model artifacts and split indices.
- **Strengths**:
  - Stratified split ($70\%$ train, $15\%$ val, $15\%$ test) with fixed seed $42$.
  - Saves split indices to `data/processed/split_indices.joblib` and metadata to `split_metadata.json`.
  - Re-uses saved split indices when present to guarantee identical splits across all scripts.
  - Zero Data Leakage: Preprocessing transformers (`SimpleImputer`, `StandardScaler`, `OneHotEncoder`) are fitted strictly during `pipeline.fit(X_train, y_train)`.
  - Nominal encoding: `gender` is one-hot encoded (`drop='if_binary'`) so nominal codes $\{1, 2\}$ do not impose artificial ordering.
- **Weaknesses / Observations**:
  - Default Random Forest baseline was unconstrained (`max_depth=None`, `min_samples_leaf=1`), causing tree memorization ($99.98\%$ train accuracy) and a huge $187.8\text{ MB}$ artifact. (Addressed in Batch 2 tuning).
- **Severity**: Low (intended as baseline comparison benchmark).

### 2.5 `src/evaluate.py`

- **Purpose**: Evaluates trained baseline models on training and validation splits. Generates accuracy, precision, recall, F1, ROC-AUC, balanced accuracy, classification reports, confusion matrix heatmaps, and ROC curves.
- **Strengths**:
  - Strictly evaluates on `X_train` and `X_val`. Never touches `X_test`.
  - Sets `MPLCONFIGDIR=/tmp/matplotlib` to prevent headless font-cache permission warnings in sandboxed environments.
  - Generates publication-ready figures (annotated confusion matrices, comparative ROC curves).
  - Explicitly calculates positive-class recall (sensitivity) and highlights clinical under-diagnosis risks.
- **Weaknesses / Observations**:
  - None detected.
- **Severity**: Clean / Pass.

### 2.6 `src/tune.py`

- **Purpose**: Executes controlled hyperparameter searches across constrained Random Forest configurations, Logistic Regression regularizations/encodings, and HistGradientBoostingClassifier.
- **Strengths**:
  - Constrains Random Forest tree depth ($10, 14, 18$) and leaf size ($10, 20, 30$), reducing model size by $>85\%$ and increasing validation ROC-AUC from $0.7661$ to $0.7946$.
  - Evaluates One-Hot vs. Ordinal representation for cholesterol and glucose.
  - Implements `HistGradientBoostingClassifier`, yielding the highest validation ROC-AUC ($0.7972$) with a compact $0.39\text{ MB}$ artifact.
  - Preserves baseline models and outputs comparison table `tuned_model_comparison.csv` and JSON report `batch2_model_selection.json`.
- **Weaknesses / Observations**:
  - Used deprecated `penalty='l1'` syntax with `solver='saga'`, triggering scikit-learn 1.9 `FutureWarning` and `UserWarning`.
- **Correction Applied**: Updated syntax to modern `penalty='elasticnet', l1_ratio=1.0, solver='saga'`, which executes identically without warnings.
- **Severity**: Medium (clean code / warning suppression).

### 2.7 `src/threshold_analysis.py`

- **Purpose**: Sweeps probability decision thresholds ($0.35, 0.40, 0.45, 0.50, 0.55, 0.60$) on validation data across all candidate models to quantify the trade-off between sensitivity (recall) and false alarms (precision/specificity).
- **Strengths**:
  - Computes complete confusion breakdowns ($TP, FP, TN, FN$) for each threshold.
  - Highlights clinical sensitivity trade-offs: lowering threshold from $0.50$ to $0.35$ captures $821$ additional CVD patients in validation data.
  - Explicitly disclaims that any threshold is "clinically optimal," explaining the need for an institutional cost matrix.
- **Weaknesses / Observations**:
  - None detected.
- **Severity**: Clean / Pass.

---

## 3. Findings & Categorized Issues

| Issue ID | File | Description | Severity | Action Taken |
| :--- | :--- | :--- | :---: | :--- |
| **CR-01** | `feature_engineering.py` | Potential `ModuleNotFoundError` when imported from outside `src/` directory. | **Medium** | Added dynamic `sys.path.insert(0, str(SRC_DIR))` guard at module entry point. |
| **CR-02** | `tune.py` | `penalty='l1'` with `solver='saga'` triggers scikit-learn 1.9 `FutureWarning`. | **Medium** | Updated to `penalty='elasticnet', l1_ratio=1.0, solver='saga'`. |
| **CR-03** | `requirements.txt` | `pytest` and its dependencies (`pluggy`, `iniconfig`) were omitted from environment manifest. | **Medium** | Appended `iniconfig==2.3.1`, `pluggy==1.7.0`, `pytest==9.2.0` to `requirements.txt`. |
| **CR-04** | Project-wide | Unsubstantiated claim in previous conversational commentary that model is "well calibrated". | **Medium** | Explicitly noted in documentation that calibration has not been formally verified; calibration curves must be evaluated before making calibration claims. |
| **CR-05** | `preprocessing.py` | `prepare_dataset()` leaves audit flags in `X` before `create_features()` filters them out. | **Low** | Verified that `feature_engineering.py` strictly whitelists `BASE_FEATURES`, preventing audit flags from entering training pipelines. |

---

## 4. Assessment Against Core Review Criteria

1. **Correctness**: All mathematical formulas (BMI, Pulse Pressure, MAP, Accuracy, Recall, Precision, Specificity, F1, ROC-AUC) match clinical and statistical standards.
2. **Readability & Organization**: Code is logically partitioned across single-responsibility files (`data_validation`, `preprocessing`, `feature_engineering`, `train`, `evaluate`, `tune`, `threshold_analysis`).
3. **Function Naming**: Follows standard PEP 8 naming conventions with explicit type annotations.
4. **Error Handling**: Missing files, unexpected shapes, and invalid categories raise informative exceptions.
5. **Path Portability**: Zero hardcoded local machine paths. Fully relative to `PROJECT_ROOT` via `pathlib`.
6. **Reproducibility**: `random_state=42` is fixed across all split operations and stochastic estimators.
7. **Data Leakage Risk**: **None**. Transformers are fitted solely on `X_train`. Validation data is evaluated only via `.transform()` within scikit-learn pipelines. Test data is completely untouched.
8. **Duplicate Code**: Feature engineering and data splitting are centralized in single modules and imported downstream rather than duplicated.
9. **Dependencies**: All imported libraries (`numpy`, `pandas`, `scikit-learn`, `joblib`, `matplotlib`, `seaborn`, `pytest`) are actively utilized and documented.
10. **Documentation Match**: Code behavior accurately reflects project design documentation and reports.
