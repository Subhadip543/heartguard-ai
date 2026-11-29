# HeartGuard AI — Project Directory Structure & Component Guide

This document explains the organization, purpose, and role of every directory and file in the `ml_cvd_70k` cardiovascular machine learning project.

---

## 1. Directory Tree Overview

```
ml_cvd_70k/
├── README.md                                 # Primary technical overview and project guide
├── requirements.txt                          # Pinned Python package dependencies
├── data/
│   ├── processed/                            # Persisted partition mappings and metadata
│   │   ├── split_indices.joblib
│   │   └── split_metadata.json
│   └── raw/                                  # Read-only raw medical examination records
│       └── cardio_train.csv
├── docs/                                     # In-depth architectural and testing documentation
│   ├── METHODOLOGY.md
│   ├── MODEL_CARD.md
│   ├── PROJECT_STRUCTURE.md
│   └── TESTING.md
├── models/                                   # Serialized scikit-learn pipeline artifacts
│   ├── hist_gradient_boosting.joblib         # Champion candidate (0.39 MB)
│   ├── logistic_regression_baseline.joblib   # Linear baseline (4.7 KB)
│   ├── logistic_regression_tuned.joblib      # Tuned linear model (4.9 KB)
│   ├── random_forest_baseline.joblib         # Unconstrained baseline RF (187.8 MB)
│   └── random_forest_tuned.joblib            # Constrained depth-14 RF (28.8 MB)
├── reports/                                  # Generated metrics, audits, and figures
│   ├── baseline_comparison.csv
│   ├── baseline_metrics.json
│   ├── batch2_model_selection.json
│   ├── code_review_report.md
│   ├── confusion_matrix_logistic_regression.png
│   ├── confusion_matrix_random_forest.png
│   ├── data_leakage_audit.md
│   ├── metrics_verification.md
│   ├── reproducibility_guide.md
│   ├── roc_comparison.png
│   ├── threshold_analysis.csv
│   ├── threshold_tradeoffs.png
│   └── tuned_model_comparison.csv
├── src/                                      # Operational source code modules
│   ├── data_validation.py
│   ├── evaluate.py
│   ├── feature_engineering.py
│   ├── preprocessing.py
│   ├── threshold_analysis.py
│   ├── train.py
│   └── tune.py
└── tests/                                    # Automated pytest test suites
    ├── test_data_pipeline.py                 # 48 tests
    ├── test_data_splitting.py                # 7 tests
    └── test_model_pipeline.py                 # 40 tests
```

---

## 2. Directory Breakdown

### `data/`
Contains dataset files. Divided into raw and processed subdirectories:
- `data/raw/cardio_train.csv`: Immutable source dataset from Kaggle (70,000 rows, semicolon-delimited). Never overwritten.
- `data/processed/split_indices.joblib`: Persisted dictionary of row indices (`train_indices`, `val_indices`, `test_indices`) ensuring that training and evaluation pipelines share identical data slices without duplicating large CSV files.
- `data/processed/split_metadata.json`: Machine-readable metadata detailing sample counts and target distributions per split.

### `docs/`
Technical and clinical documentation for academic defense and audit:
- `METHODOLOGY.md`: Comprehensive exposition of data cleaning, outlier handling, feature derivation, and training philosophy.
- `MODEL_CARD.md`: Standardized model card documenting inputs, performance, intended/prohibited use, and clinical limitations.
- `TESTING.md`: Test strategy, test descriptions, commands, and actual execution results.
- `PROJECT_STRUCTURE.md`: This reference file.

### `models/`
Self-contained, deployable `scikit-learn` Pipeline artifacts:
- `hist_gradient_boosting.joblib`: The selected champion candidate ($0.39\text{ MB}$). Includes median imputers, nominal gender one-hot encoding, and gradient-boosted trees.
- `logistic_regression_baseline.joblib`: Baseline linear model with median imputation, one-hot gender encoding, standard scaling, and L2 penalty.
- `logistic_regression_tuned.joblib`: Regularized logistic regression evaluating one-hot encoded cholesterol/glucose with $C=0.1$.
- `random_forest_baseline.joblib`: Initial baseline random forest ($187.8\text{ MB}$), exhibiting unconstrained tree depth and training memorization.
- `random_forest_tuned.joblib`: Regularized random forest ($28.8\text{ MB}$) with `max_depth=14` and `min_samples_leaf=20`.

### `reports/`
Audit reports, serialized performance metrics, and visualization figures:
- `code_review_report.md`: Formal source code review assessing correctness, readability, leakage, and applied corrections.
- `data_leakage_audit.md`: Formal verification proving zero leakage into validation and test sets.
- `metrics_verification.md`: Mathematical audit verifying all reported metrics against confusion matrices.
- `reproducibility_guide.md`: Step-by-step setup and command manual for exact experimental replication.
- `baseline_comparison.csv` & `baseline_metrics.json`: Batch 1 baseline evaluation metrics.
- `tuned_model_comparison.csv` & `batch2_model_selection.json`: Batch 2 model tuning metrics and candidate selection log.
- `threshold_analysis.csv`: Detailed sensitivity/specificity breakdown across 6 classification thresholds ($0.35$ to $0.60$).
- `confusion_matrix_*.png`, `roc_comparison.png`, `threshold_tradeoffs.png`: High-resolution figures.

### `src/`
Operational source code modules:
- `data_validation.py`: Ingestion schema checks, null detection, categorical domain validation, and age boundary assertions.
- `preprocessing.py`: Biological outlier conversion to `NaN` (height, weight, SBP, DBP, inverted BP) and ID removal.
- `feature_engineering.py`: Computes derived clinical indicators (`bmi`, `pulse_pressure`, `map`) and restricts feature matrix strictly to the 14 predictive features.
- `train.py`: Stratified data splitting, Pipeline assembly, baseline model fitting, and split index persistence.
- `evaluate.py`: Evaluation of baseline models on train and validation sets, producing confusion heatmaps and ROC curves.
- `tune.py`: Hyperparameter tuning for Random Forest, Logistic Regression, and HistGradientBoosting.
- `threshold_analysis.py`: Probability decision threshold sweep mapping clinical sensitivity trade-offs.

### `tests/`
Automated test suites executed with `pytest`:
- `test_data_pipeline.py` (48 tests): Validates ingestion schema rules, outlier filtering boundaries, immutability, and derived feature formulas.
- `test_data_splitting.py` (7 tests): Validates partition sizing, mutual exclusivity, stratification consistency, and determinism.
- `test_model_pipeline.py` (40 tests): Validates pipeline loading, output shapes, binary bounds, missing value handling, schema enforcement, and serialization stability.
