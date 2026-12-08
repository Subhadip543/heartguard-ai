# HeartGuard AI — Comprehensive Data Leakage & Split Audit

**Auditor Role**: Senior Machine Learning QA Engineer & Code Reviewer  
**Project**: HeartGuard AI (`ml_cvd_70k`)  
**Scope**: Pipeline transformations, partitioning logic, model fitting, and validation workflows  
**Date**: November 2026 (Updated Batch 2.5)  
**Audit Outcome**: **PASS — NO LEAKAGE IDENTIFIED IN INSPECTED WORKFLOW**  

---

## 1. Executive Summary

Data leakage occurs when information from outside the training dataset is inadvertently used to create or tune a model, leading to overly optimistic performance estimates that fail to generalize to unseen data.

This quality assurance audit evaluated all data flow stages in `ml_cvd_70k`:
1. Ingestion & Preprocessing
2. Dataset Partitioning
3. Feature Imputation, Encoding, and Scaling
4. Model Training & Hyperparameter Tuning
5. Threshold Analysis
6. Held-out Test Partition Isolation

**Key Finding**:
No leakage was identified in the inspected training, validation, and threshold-selection workflow. Preprocessing statistics (medians, standard deviations, means, categories) and model parameters are derived exclusively from the training dataset ($N = 49,000$). The test partition ($N = 10,500$) has not been loaded, predicted on, evaluated, or inspected.

To maintain scientific integrity, this audit explicitly categorizes findings into:
1. **Automated tests executed**
2. **Source-code inspection performed**
3. **Assumptions and scope limits not independently verified**

---

## 2. Categorization of Audit Evidence

### 2.1 Automated Tests Executed (`tests/test_data_splitting.py`)
The following structural properties were verified via programmatic assertions executed by `pytest`:
- **Partition Sizes**: Training = $49,000$ ($70.00\%$), Validation = $10,500$ ($15.00\%$), Testing = $10,500$ ($15.00\%$). Total = $70,000$ records.
- **Within-Split Uniqueness**:
  $$\text{len}(\text{train\_indices}) == \text{len}(\text{set}(\text{train\_indices})) = 49,000$$
  $$\text{len}(\text{val\_indices}) == \text{len}(\text{set}(\text{val\_indices})) = 10,500$$
  $$\text{len}(\text{test\_indices}) == \text{len}(\text{set}(\text{test\_indices})) = 10,500$$
  Zero duplicate row indices exist within any partition.
- **Index Set Disjointness**:
  $$\mathcal{I}_{\text{train}} \cap \mathcal{I}_{\text{val}} = \emptyset, \quad \mathcal{I}_{\text{train}} \cap \mathcal{I}_{\text{test}} = \emptyset, \quad \mathcal{I}_{\text{val}} \cap \mathcal{I}_{\text{test}} = \emptyset$$
- **Full Coverage**:
  $$\mathcal{I}_{\text{train}} \cup \mathcal{I}_{\text{val}} \cup \mathcal{I}_{\text{test}} = \{0, 1, 2, \dots, 69999\}$$
- **Stratification Consistency**: Target ratio ($cardio=1$) is $49.971\% \pm 0.001\%$ across all three splits ($24,485$ train, $5,247$ val, $5,247$ test).
- **Index Immutability**: Split index arrays match persisted file `data/processed/split_indices.joblib` deterministically.

### 2.2 Source-Code Inspection Performed
The following workflow properties were verified through rigorous line-by-line static inspection:
- **Pipeline Encapsulation**: In `train.py` and `tune.py`, all preprocessing transformers (`SimpleImputer`, `StandardScaler`, `OneHotEncoder`) are encapsulated inside `sklearn.pipeline.Pipeline`. Transformer `.fit()` is invoked exclusively with `(X_train, y_train)`. Validation inputs are transformed using learned training statistics without re-estimation.
- **Row-Independent Feature Engineering**: In `feature_engineering.py`, derived variables (`bmi`, `pulse_pressure`, `map`) are calculated strictly row-wise. No batch-level statistics (e.g., column means, group medians, min-max bounds) are computed across records.
- **Audit Flag & Target Filtering**: In `feature_engineering.py`, model inputs are whitelisted to `BASE_FEATURES` (11 base + 3 derived = 14 features). Patient `id`, target `cardio`, and quality audit flags (`height_invalid`, etc.) are dropped before model consumption.
- **Tuning & Selection Isolation**: In `tune.py`, hyperparameter optimization and model selection metrics are computed exclusively on `X_val`. The variable `test_indices` is never loaded or referenced in `tune.py`.
- **Threshold Analysis Isolation**: In `threshold_analysis.py`, probability thresholds are swept exclusively across `X_val` and `y_val`.

### 2.3 Assumptions & Scope Limits Not Independently Verified
The following scope boundaries and external factors have not been independently proven and remain operational assumptions:
- **Raw Data Provenance**: The raw CSV dataset (`cardio_train.csv`) is assumed to have been gathered observational cohort data as published by sulianova on Kaggle. Pre-collection recording biases, sensor calibration differences across clinics, or potential patient re-examinations with different IDs cannot be audited from the CSV alone.
- **Test Set Quarantine**: By design, the held-out test partition ($N = 10,500$) has not been loaded, predicted on, evaluated, or inspected. While code inspection confirms it was never called, its actual empirical performance and distribution invariance remain unobserved until formal test unblinding in Batch 3.
- **Terminology Precision**: This report does not claim a formal mathematical proof of zero leakage in all theoretical dimensions; rather, **no leakage was identified in the inspected training, validation, and threshold-selection workflow**.

---

## 3. Code-Level Leakage Audit

### 3.1 Preprocessing & Transformer Fitting

- **Imputation (`SimpleImputer(strategy='median')`)**:
  - Imputers are components of the `scikit-learn` Pipeline.
  - In [train.py](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/src/train.py#L200-L235), `pipeline.fit()` is called **only** with `X_train` and `y_train`.
  - Feature medians (e.g. median ap_hi, ap_lo, bmi) are computed strictly on the $49,000$ training records. Validation inputs are transformed using these learned training medians. No validation summary statistics ever enter the imputer.

- **Feature Scaling (`StandardScaler()`)**:
  - `StandardScaler()` is inside the `ColumnTransformer` inside the Pipeline.
  - Means ($\mu$) and standard deviations ($\sigma$) are calculated exclusively on `X_train`.
  - During evaluation, validation data is standardized using the training set's $\mu_{\text{train}}$ and $\sigma_{\text{train}}$.

- **Categorical Encoding (`OneHotEncoder(drop='if_binary')`)**:
  - Categories are learned only during `pipeline.fit(X_train)`.
  - `handle_unknown='ignore'` is set to ensure that unseen categories in downstream evaluation produce zero-vectors without throwing errors or altering fitted categories.

### 3.2 Target Isolation

- In `preprocessing.prepare_dataset()`:
  - `y = data["cardio"].copy()` is split out immediately.
  - Predictive feature matrix `X` has `cardio` and `id` dropped.
  - In `feature_engineering.create_features()`:
    - Features are strictly filtered using `BASE_FEATURES = [...]` plus derived columns.
    - Neither target `cardio` nor data audit flags (`height_invalid`, etc.) can leak into model inputs.

### 3.3 Model Selection & Hyperparameter Tuning

- In [tune.py](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/src/tune.py#L320-L380):
  - Every candidate model (Random Forest configurations, Logistic Regression variants, HistGradientBoosting) is fitted **strictly on `X_train`**.
  - Performance scoring (ROC-AUC, F1, balanced accuracy) is computed on `X_val`.
  - The champion model selection is based **exclusively on validation metrics**.

### 3.4 Threshold Analysis

- In [threshold_analysis.py](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/src/threshold_analysis.py#L110-L140):
  - Probability predictions are generated on `X_val`.
  - Confusion metrics ($TP, FP, TN, FN$) across thresholds $0.35$ through $0.60$ are derived strictly from validation outcomes.

---

## 4. Test Set Isolation Verification

| Check | Requirement | Audit Evidence | Result |
| :--- | :--- | :--- | :---: |
| **Test Set Fitting** | Never passed to `fit()` or `fit_transform()` | Confirmed: All `.fit()` calls throughout `train.py` and `tune.py` take `(X_train, y_train)` only. | **PASS** |
| **Test Set Validation** | Never used for model selection | Confirmed: `tuned_model_comparison.csv` and `batch2_model_selection.json` evaluate only `X_val`. | **PASS** |
| **Test Set Thresholds** | Never used for threshold sweeping | Confirmed: `threshold_analysis.py` passes `X_val` only. | **PASS** |
| **Test Set Documentation** | No test metrics reported in reports | Confirmed: All reports cite `Training` and `Validation` metrics only. | **PASS** |
| **Physical Isolation** | Test row indices preserved | Saved in `split_indices.joblib['test_indices']` ($10,500$ rows) for future test evaluation. | **PASS** |

---

## 5. Audit Conclusion

No leakage was identified in the inspected training, validation, and threshold-selection workflow. All pipelines adhere strictly to scikit-learn best practices, encapsulating preprocessing inside fitted pipeline objects on training data. The 15% held-out test partition ($N = 10,500$) has not been loaded, predicted on, evaluated, or inspected, and remains quarantined for independent evaluation in Batch 3.
