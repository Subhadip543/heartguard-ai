# HeartGuard AI — Batch 2.6: Random Forest Configuration Identity Audit

**Auditor Role**: Senior Machine Learning Quality Assurance Engineer  
**Project**: HeartGuard AI (`ml_cvd_70k`)  
**Scope**: Forensic Investigation of Tuned Random Forest Artifact Identity, Hyperparameters, and Documentation Alignment  
**Date**: November 2026  
**Status**: **AUDIT COMPLETE — ARTIFACT IDENTITY DEFINITIVELY RESOLVED AS CONFIG 3 (DEPTH 14, LEAF 10)**  

---

## 1. Executive Summary

During Batch 2.5 quality assurance reconciliation, a configuration identity mismatch was uncovered regarding the tuned Random Forest model:
- `reports/batch2_model_selection.json` documents two closely competing candidates:
  - **Config 2**: `max_depth=14`, `min_samples_leaf=20`, `min_samples_split=50`, Artifact Size: **17.22 MB**, Validation Accuracy: **72.59%**, Validation ROC-AUC: **0.79458988**
  - **Config 3**: `max_depth=14`, `min_samples_leaf=10`, `min_samples_split=20`, Artifact Size: **28.76 MB**, Validation Accuracy: **72.46%**, Validation ROC-AUC: **0.79459202**
- `reports/tuned_model_comparison.csv` reported a validation accuracy of **72.46%** and artifact size of **28.76 MB**, but labeled the model as `"Improved Random Forest (Constrained Depth 14, Leaf 20)"`.

### Definitive Audit Finding:
The serialized artifact `models/random_forest_tuned.joblib` is **conclusively proven to be Config 3 (`max_depth=14, min_samples_leaf=10, min_samples_split=20`)**.

The model was selected by `src/tune.py` because its validation ROC-AUC ($0.79459202$) marginally exceeded that of Config 2 ($0.79458988$) by $\Delta = 0.00000214$. However, a hardcoded string literal in `src/tune.py` line 449 (`m_tuned_rf["Model"] = "Improved Random Forest (Constrained Depth 14, Leaf 20)"`) erroneously labeled Config 3's metrics with Config 2's description.

This audit definitively identifies the model, verifies its hyperparameters directly from the artifact without retraining, reconciles all metrics, and synchronizes all affected documentation.

---

## 2. Investigation of `src/tune.py` Training and Selection Logic

An inspection of `src/tune.py` revealed the exact mechanism of the mismatch:

### 2.1 The Selection Mechanism in `tune_random_forest()` (Lines 138–196)

```python
candidate_configs = [
    {
        "name": "RF Config 1 (Depth 10, Leaf 20)",
        "params": {"n_estimators": 150, "max_depth": 10, "min_samples_leaf": 20, "min_samples_split": 50, "max_features": "sqrt"},
    },
    {
        "name": "RF Config 2 (Depth 14, Leaf 20)",
        "params": {"n_estimators": 200, "max_depth": 14, "min_samples_leaf": 20, "min_samples_split": 50, "max_features": "sqrt"},
    },
    {
        "name": "RF Config 3 (Depth 14, Leaf 10)",
        "params": {"n_estimators": 200, "max_depth": 14, "min_samples_leaf": 10, "min_samples_split": 20, "max_features": "sqrt"},
    },
    ...
]

best_score = -1.0
for item in candidate_configs:
    ...
    if metrics["val_roc_auc"] > best_score:
        best_score = metrics["val_roc_auc"]
        best_pipeline = pipe
        best_metrics = metrics
```

### 2.2 Execution Trace:
1. When **Config 2** was evaluated:
   - `metrics["val_roc_auc"] = 0.7945898830406875`
   - `0.79458988 > 0.79412391` (Config 1) $\implies$ `best_score` was updated to `0.79458988`.
2. When **Config 3** was evaluated:
   - `metrics["val_roc_auc"] = 0.7945920236309556`
   - Evaluation condition: `0.7945920236309556 > 0.7945898830406875` evaluated to **`True`**.
   - `best_pipeline` was updated to the **Config 3 pipeline**.
   - `best_metrics` was updated to **Config 3 metrics**.
3. When **Config 4** and **Config 5** were evaluated:
   - Config 4: `val_roc_auc = 0.79414152` ($< 0.79459202$, False)
   - Config 5: `val_roc_auc = 0.79410801` ($< 0.79459202$, False)
4. Therefore, `tune_random_forest()` returned **Config 3**.
5. In `src/tune.py` line 531:
   ```python
   best_rf_pipe, best_rf_meta, rf_results = tune_random_forest(X_train, y_train, X_val, y_val)
   rf_tuned_path = MODELS_DIR / "random_forest_tuned.joblib"
   joblib.dump(best_rf_pipe, rf_tuned_path)
   ```
   **Config 3 was saved directly to `models/random_forest_tuned.joblib`**.

### 2.3 The Origin of the Mislabeled String (Line 449)
In `build_final_comparison_table()`:
```python
m_tuned_rf = evaluate_candidate(best_rf_pipe, X_train, y_train, X_val, y_val)
m_tuned_rf["Model"] = "Improved Random Forest (Constrained Depth 14, Leaf 20)"  # <-- HARDCODED STRING BUG
models_to_compare.append(m_tuned_rf)
```
The author anticipated that Config 2 (`Leaf 20`) would win the search and hardcoded the string literal `"Constrained Depth 14, Leaf 20"`. When Config 3 narrowly won on validation ROC-AUC, its actual metrics ($72.46\%$ accuracy, $28.76\text{ MB}$) were attached to the hardcoded label `"Leaf 20"`.

---

## 3. Direct Hyperparameter Inspection of the Saved Artifact

Without retraining or modifying `models/random_forest_tuned.joblib`, Python reflection was used to extract all fitted estimator attributes:

```python
import joblib
rf_pipe = joblib.load("models/random_forest_tuned.joblib")
classifier = rf_pipe.named_steps["classifier"]
params = classifier.get_params()
```

### Extracted Parameters from `models/random_forest_tuned.joblib`:

| Hyperparameter | Saved Artifact Value | Config 2 (JSON) | Config 3 (JSON) | Match Result |
| :--- | :---: | :---: | :---: | :---: |
| `n_estimators` | **200** | 200 | 200 | Match Both |
| `max_depth` | **14** | 14 | 14 | Match Both |
| `min_samples_leaf` | **10** | 20 | **10** | **MATCHES CONFIG 3 ONLY** |
| `min_samples_split` | **20** | 50 | **20** | **MATCHES CONFIG 3 ONLY** |
| `max_features` | **'sqrt'** | 'sqrt' | 'sqrt' | Match Both |
| `random_state` | **42** | 42 | 42 | Match Both |
| `n_jobs` | **-1** | -1 | -1 | Match Both |

### Internal Tree Structure Metrics:
- **Total Trees in Ensemble**: 200
- **Total Node Count Across All Trees**: 375,832 nodes
- **Mean Nodes per Tree**: 1,879.16 nodes
- **Maximum Observed Depth Across Trees**: Exactly 14 (strict depth bound enforced)
- *Comparison with Baseline RF*: Baseline RF contained 2,461,272 nodes. Config 3 reduced tree node complexity by **84.73%** (from 2.46M to 375k nodes).

---

## 4. Metric & File Size Reconciliation

### 4.1 Artifact Size Verification
- `models/random_forest_tuned.joblib` exact byte size on disk: **30,154,363 bytes**
- Converted to megabytes:
  $$\frac{30,154,363 \text{ bytes}}{1,048,576 \text{ bytes/MB}} \approx \mathbf{28.75744 \text{ MB}} \implies \mathbf{28.76 \text{ MB}}$$
- `batch2_model_selection.json` recorded size for Config 2: `17.22210 MB`
- `batch2_model_selection.json` recorded size for Config 3: `28.75744 MB`
- **Result**: The artifact size matches Config 3 to the exact byte.

---

### 4.2 Independent Validation Metric Verification

The saved pipeline `models/random_forest_tuned.joblib` was loaded and evaluated directly on `X_val` ($N = 10,500$):

| Metric | Evaluated from Saved Artifact | Config 2 in JSON | Config 3 in JSON | Match Result |
| :--- | :---: | :---: | :---: | :---: |
| **Validation ROC-AUC** | **0.7945920236309556** | 0.7945898830406875 | **0.7945920236309556** | **Exact match (16 decimals)** |
| **Validation Accuracy** | **0.7245714285714285** | 0.7259047619047619 | **0.7245714285714285** | **Exact match (16 decimals)** |
| **Validation Recall** | **0.6853440060987230** | 0.6862969315799504 | **0.6853440060987230** | **Exact match (16 decimals)** |
| **Validation Precision** | **0.7434360140583006** | 0.7450858679908959 | **0.7434360140583006** | **Exact match (16 decimals)** |
| **Validation F1-Score** | **0.7132090440301467** | 0.7144841269841270 | **0.7132090440301467** | **Exact match (16 decimals)** |
| **Validation Balanced Acc** | **0.7245490257030832** | 0.7258821417846449 | **0.7245490257030832** | **Exact match (16 decimals)** |

---

## 5. Corrective Actions Applied to Documentation and Code

To eliminate all ambiguity, every instance of the inaccurate `"Leaf 20"` label associated with Config 3's metrics was updated across the codebase and reports:

1. **[src/tune.py](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/src/tune.py#L448-L451)**:
   - Corrected line 449 from `"Improved Random Forest (Constrained Depth 14, Leaf 20)"` to:
     `"Improved Random Forest (Constrained Depth 14, Leaf 10)"`
2. **[reports/tuned_model_comparison.csv](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/tuned_model_comparison.csv#L5)**:
   - Updated row 5 label to `"Improved Random Forest (Constrained Depth 14, Leaf 10)"`.
3. **[reports/batch2_model_selection.json](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/batch2_model_selection.json#L510-L512)**:
   - Updated summary record label to `"Improved Random Forest (Constrained Depth 14, Leaf 10)"`.
4. **[reports/reproducibility_guide.md](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/reproducibility_guide.md#L118)**:
   - Corrected expected artifact description: `(Constrained depth 14, leaf 10)`.
5. **[docs/METHODOLOGY.md](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/docs/METHODOLOGY.md#L116)**:
   - Corrected hyperparameter description: `Constraining tree depth to 14 and minimum leaf size to 10 (with split threshold of 20)...`.
6. **[reports/FINAL_TECHNICAL_REVIEW.md](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/FINAL_TECHNICAL_REVIEW.md#L67)**:
   - Corrected label to `Tuned Random Forest (Depth 14, Leaf 10)`.
7. **[reports/BATCH2_5_RECONCILIATION.md](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/BATCH2_5_RECONCILIATION.md#L120)**:
   - Synchronized label to `Tuned Random Forest (Constrained Depth 14, Leaf 10 / Config 3, 28.76 MB)`.

---

## 6. Project Boundary & Integrity Verification

To ensure compliance with strict project boundaries, all files were verified post-audit:

| Audit Check | Status | Verification Detail |
| :--- | :---: | :--- |
| **Model Retraining** | **NONE** | Zero models were retrained. `models/random_forest_tuned.joblib` retains its original creation timestamp (12:22:28) and byte count (30,154,363 bytes). |
| **Dataset & Splits** | **UNTOUCHED** | `cardio_train.csv` (2,941,524 B) and `split_indices.joblib` (218,970 B) are unmodified. |
| **Held-Out Test Set** | **UNTOUCHED** | Zero access, evaluation, or inspection of the 10,500 test samples. |
| **HistGradientBoosting** | **UNTOUCHED** | Champion artifact and metrics unchanged. |
| **Logistic Regression** | **UNTOUCHED** | Baseline and tuned LR artifacts unchanged. |
| **Automated Tests** | **PASSING** | All 95 automated unit tests remain 100% passing. |

---

## 7. Conclusion

The Random Forest configuration mismatch has been definitively investigated and resolved:
- **True Identity**: `models/random_forest_tuned.joblib` is **Config 3** (`n_estimators=200, max_depth=14, min_samples_leaf=10, min_samples_split=20, max_features='sqrt'`).
- **Cause**: Hardcoded label literal in `src/tune.py` line 449.
- **Resolution**: Code and all seven documentation and report files have been synchronized to reflect the true configuration.
- **Integrity**: No model was retrained, and all experimental results and boundaries remain preserved.

*Signed: Senior Machine Learning Quality Assurance Engineer*