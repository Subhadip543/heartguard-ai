# HeartGuard AI — Reproducibility & Replication Guide

**Project**: HeartGuard AI (`ml_cvd_70k`)  
**Purpose**: Step-by-step instructions for reproducing the entire data pipeline, model training, tuning, threshold analysis, and testing workflows.

---

## 1. System & Environment Specifications

- **Operating System**: macOS (Darwin 24.3.0 / Apple Silicon ARM64 / x86_64 compatible; cross-platform Linux/POSIX compatible)
- **Python Version**: `3.13.7` (Compatible with Python `3.10` through `3.13`)
- **Key Libraries**:
  - `scikit-learn==1.9.1`
  - `pandas==3.1.1`
  - `numpy==2.5.5`
  - `joblib==1.6.0`
  - `matplotlib==3.11.2`
  - `seaborn==0.13.2`
  - `pytest==9.2.0`
  - `iniconfig==2.3.1`
  - `pluggy==1.7.0`

---

## 2. Environment Setup

From the repository root `heartguard-ai/`:

```bash
# 1. Create a dedicated virtual environment
python3 -m venv ml_cvd_70k/.venv

# 2. Activate the virtual environment
source ml_cvd_70k/.venv/bin/activate

# 3. Install pinned dependencies
pip install -r ml_cvd_70k/requirements.txt
```

---

## 3. Dataset Configuration

- **Dataset File**: `ml_cvd_70k/data/raw/cardio_train.csv`
- **Source**: Kaggle Cardiovascular Disease Dataset by sulianova
- **Delimiter**: Semicolon (`;`)
- **Properties**: 70,000 rows, 13 raw columns (11 predictive features, `id`, and binary target `cardio`)
- **Integrity**: The original raw CSV file is **strictly read-only** and never modified or overwritten by any script.

---

## 4. Execution Commands

All scripts can be executed either from the **repository root** or directly from inside `ml_cvd_70k/src/`.

### 4.1 Step 1: Run Data Validation

Checks the raw dataset for schema violations, missing values, duplicate IDs, and categorical boundaries.

```bash
# From repository root:
source ml_cvd_70k/.venv/bin/activate
python ml_cvd_70k/src/data_validation.py

# Or from inside ml_cvd_70k/src/:
cd ml_cvd_70k/src && python data_validation.py
```
*Expected Result*: `VALIDATION PASSED` logged to console.

### 4.2 Step 2: Run Preprocessing & Feature Engineering Verification

Computes derived clinical features (`bmi`, `pulse_pressure`, `map`) and inspects missing value conversions.

```bash
# Preprocessing audit:
python ml_cvd_70k/src/preprocessing.py

# Feature engineering audit:
python ml_cvd_70k/src/feature_engineering.py
```
*Expected Result*: Model feature matrix output of shape `(70000, 14)` with zero target leakage.

### 4.3 Step 3: Run Baseline Model Training (Batch 1)

Partitions the data into stratified splits (70% train, 15% val, 15% test; seed=42) and trains baseline Logistic Regression and Random Forest models.

```bash
python ml_cvd_70k/src/train.py
```
*Expected Artifacts Produced*:
- `ml_cvd_70k/data/processed/split_indices.joblib`
- `ml_cvd_70k/data/processed/split_metadata.json`
- `ml_cvd_70k/models/logistic_regression_baseline.joblib`
- `ml_cvd_70k/models/random_forest_baseline.joblib`

### 4.4 Step 4: Run Baseline Evaluation

Evaluates both baseline models on training and validation sets.

```bash
python ml_cvd_70k/src/evaluate.py
```
*Expected Reports Produced*:
- `ml_cvd_70k/reports/baseline_comparison.csv`
- `ml_cvd_70k/reports/baseline_metrics.json`
- `ml_cvd_70k/reports/confusion_matrix_logistic_regression.png`
- `ml_cvd_70k/reports/confusion_matrix_random_forest.png`
- `ml_cvd_70k/reports/roc_comparison.png`

### 4.5 Step 5: Run Model Improvement & Hyperparameter Tuning (Batch 2)

Performs controlled tuning of Random Forest, regularized Logistic Regression (Ordinal vs. One-Hot), and trains `HistGradientBoostingClassifier`.

```bash
python ml_cvd_70k/src/tune.py
```
*Expected Artifacts Produced*:
- `ml_cvd_70k/models/random_forest_tuned.joblib` (Constrained depth 14, leaf 10)
- `ml_cvd_70k/models/logistic_regression_tuned.joblib` (One-Hot L2, C=0.1)
- `ml_cvd_70k/models/hist_gradient_boosting.joblib` (Champion Candidate)
- `ml_cvd_70k/reports/tuned_model_comparison.csv`
- `ml_cvd_70k/reports/batch2_model_selection.json`

### 4.6 Step 6: Run Decision Threshold Analysis

Sweeps probability thresholds ($0.35$ through $0.60$) on validation data to map clinical sensitivity vs. false positive tradeoffs.

```bash
python ml_cvd_70k/src/threshold_analysis.py
```
*Expected Reports Produced*:
- `ml_cvd_70k/reports/threshold_analysis.csv`
- `ml_cvd_70k/reports/threshold_tradeoffs.png`

### 4.7 Step 7: Run the Automated Test Suite

Executes all 95 automated unit, integration, and leakage verification tests.

```bash
pytest ml_cvd_70k/tests -v
```
*Expected Result*: `95 passed in ~17s`.

---

## 5. Expected Artifact Locations

```
ml_cvd_70k/
├── data/
│   ├── processed/
│   │   ├── split_indices.joblib              # Persisted train/val/test index dictionary
│   │   └── split_metadata.json               # Sample counts and class balance metadata
│   └── raw/
│       └── cardio_train.csv                  # Immutable raw dataset (Kaggle sulianova)
├── models/
│   ├── hist_gradient_boosting.joblib         # Champion model (0.39 MB)
│   ├── logistic_regression_baseline.joblib   # Baseline linear model (4.7 KB)
│   ├── logistic_regression_tuned.joblib      # Tuned linear model (4.9 KB)
│   ├── random_forest_baseline.joblib         # Unconstrained RF (187.8 MB)
│   └── random_forest_tuned.joblib            # Constrained RF (28.8 MB)
├── reports/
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
├── src/
│   ├── data_validation.py
│   ├── evaluate.py
│   ├── feature_engineering.py
│   ├── preprocessing.py
│   ├── threshold_analysis.py
│   ├── train.py
│   └── tune.py
└── tests/
    ├── test_data_pipeline.py                 # 48 tests
    ├── test_data_splitting.py                # 7 tests
    └── test_model_pipeline.py                 # 40 tests
```
