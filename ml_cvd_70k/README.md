# HeartGuard AI — 70k Cardiovascular Disease ML Project

[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests: Pytest (95 passed)](https://img.shields.io/badge/tests-95%20passed-brightgreen.svg)]()
[![Code Style: Clean](https://img.shields.io/badge/code%20style-PEP%208-blueviolet.svg)]()

> **Notice**: This is an academic research and engineering college project. The models implemented herein are **not clinically validated** and are **not suitable for clinical diagnosis or medical decision-making**.

---

## 1. Project Overview

HeartGuard AI is an academic machine learning benchmark project focused on predicting cardiovascular disease (CVD) presence from physiological, biometric, and lifestyle indicators. 

Located in `ml_cvd_70k/`, this project represents a modern, reproducible ML implementation operating on a 70,000-record clinical dataset, distinct from earlier legacy prototypes.

---

## 2. Project Objectives

1. **Leakage-Free Architecture**: Enforce strict separation between training, validation, and test data, wrapping all feature transformations within `scikit-learn` Pipelines.
2. **Robust Outlier Handling**: Filter physiologically implausible medical readings into missing values without discarding patient records.
3. **Rigorous Model Exploration**: Progress from baseline models (Logistic Regression, Random Forest) to regularized and gradient-boosted architectures (`HistGradientBoostingClassifier`).
4. **Clinical Sensitivity Awareness**: Quantify and analyze the trade-off between True Positive recall (minimizing missed cases of CVD) and False Positive burden across classification decision thresholds.
5. **Comprehensive Test Coverage & Reproducibility**: Provide full test automation (95 tests) and deterministic execution.

---

## 3. Dataset Description and Source

- **Dataset**: Cardiovascular Disease Dataset (`cardio_train.csv`)
- **Source**: Published on Kaggle by Svetlana Ulianova (sulianova)
- **Sample Size**: 70,000 patient examination records
- **Format**: Semicolon-delimited CSV (`;`)
- **Target Variable**: `cardio` (Binary: `0` = Absence of CVD, `1` = Presence of CVD)
- **Target Distribution**:
  - `0`: 35,021 patients (50.03%)
  - `1`: 34,979 patients (49.97%)
  - Target classes are naturally balanced; no synthetic oversampling (SMOTE) is required or used.

---

## 4. Dataset Schema

The raw dataset contains 13 columns (1 ID, 11 predictive features, 1 target):

| Column | Type | Unit / Encoding | Description |
| :--- | :--- | :--- | :--- |
| `id` | Integer | ID | Unique patient identifier (dropped from model inputs) |
| `age` | Integer | Days | Patient age in days (converted to years) |
| `gender` | Categorical | 1: Female, 2: Male | Biological sex (treated as nominal) |
| `height` | Float | Centimeters (cm) | Measured height |
| `weight` | Float | Kilograms (kg) | Measured body weight |
| `ap_hi` | Float | mmHg | Systolic blood pressure (SBP) |
| `ap_lo` | Float | mmHg | Diastolic blood pressure (DBP) |
| `cholesterol` | Categorical | 1: Normal, 2: Above Normal, 3: Well Above Normal | Serum cholesterol level |
| `gluc` | Categorical | 1: Normal, 2: Above Normal, 3: Well Above Normal | Fasting blood glucose level |
| `smoke` | Binary | 0: Non-smoker, 1: Smoker | Tobacco smoking status |
| `alco` | Binary | 0: No, 1: Yes | Alcohol intake status |
| `active` | Binary | 0: No, 1: Yes | Physical activity status |
| `cardio` | Binary | 0: Absence, 1: Presence | Cardiovascular disease label (Target) |

---

## 5. Data Validation Methodology

Implemented in `src/data_validation.py`, the validation stage executes prior to data ingestion:
- **Schema Enforcement**: Confirms all 13 required columns exist and halts if unexpected columns appear.
- **Missing Value Check**: Asserts that raw CSV fields contain zero nulls before preprocessing.
- **Duplicate ID Detection**: Validates that all 70,000 patient IDs are unique.
- **Categorical Domain Verification**: Confirms variables strictly match allowed discrete values (`gender ∈ {1, 2}`, `cholesterol ∈ {1, 2, 3}`, `gluc ∈ {1, 2, 3}`, `smoke ∈ {0, 1}`, etc.).
- **Age Sanity**: Asserts that ages in days fall within a realistic human lifespan (0 to 120 years).

---

## 6. Preprocessing Methodology

Implemented in `src/preprocessing.py`:
- **Age Conversion**: Age in days is converted to years using $\text{age}_{\text{years}} = \frac{\text{age}_{\text{days}}}{365.25}$.
- **Imputation Strategy (No Record Dropping)**: Rather than silently dropping patients with recording errors (which would distort population demographics), biologically impossible values are marked as missing (`np.nan`):
  - Height invalid if $< 120\text{ cm}$ or $> 220\text{ cm}$ ($53$ records)
  - Weight invalid if $< 30\text{ kg}$ or $> 250\text{ kg}$ ($7$ records)
  - Systolic blood pressure invalid if $< 70\text{ mmHg}$ or $> 250\text{ mmHg}$ ($229$ records)
  - Diastolic blood pressure invalid if $< 40\text{ mmHg}$ or $> 150\text{ mmHg}$ ($1,034$ records)
  - Blood pressure relationship invalid if $\text{ap\_hi} \le \text{ap\_lo}$ ($1,236$ records; when inverted or equal, neither reading can be trusted, so both are set to `np.nan`).
- Missing measurements are subsequently imputed using median imputation within scikit-learn Pipelines fitted strictly on training data.

---

## 7. Feature Engineering Formulas

Implemented in `src/feature_engineering.py`, creating 14 model features (11 base + 3 derived):

1. **Body Mass Index (BMI)**:
   $$\text{BMI} = \frac{\text{weight (kg)}}{(\text{height (m)})^2} = \frac{\text{weight}}{(\text{height} / 100)^2}$$
2. **Pulse Pressure**:
   $$\text{Pulse Pressure} = \text{ap\_hi} - \text{ap\_lo}$$
   *Clinical Significance*: Reflects arterial stiffness and pulsatile vascular stress.
3. **Mean Arterial Pressure (MAP)**:
   $$\text{MAP} \approx \frac{\text{ap\_hi} + 2 \cdot \text{ap\_lo}}{3}$$
   *Clinical Significance*: Measures average arterial pressure during a single cardiac cycle, quantifying steady-state organ perfusion.

---

## 8. Train / Validation / Test Methodology

Data is partitioned using stratified sampling with a fixed random seed (`random_state=42`):
- **Training Set ($70\%$)**: 49,000 samples (Class 0: 24,515; Class 1: 24,485)
- **Validation Set ($15\%$)**: 10,500 samples (Class 0: 5,253; Class 1: 5,247)
- **Held-out Test Set ($15\%$)**: 10,500 samples (Class 0: 5,253; Class 1: 5,247)

> [!IMPORTANT]
> **Strict Test Isolation**: The test set is **never accessed** during model fitting, feature scaling, imputation, hyperparameter tuning, or decision threshold analysis. Split indices are persisted in `data/processed/split_indices.joblib`.

---

## 9. Models Experimented With

1. **Logistic Regression (Baseline & Regularized)**: Linear baseline with median imputation, nominal encoding for gender, and standard scaling. Evaluated with L1 (elasticnet) and L2 penalties across $C \in \{0.01, 0.1, 1.0, 10.0\}$.
2. **Random Forest Classifier (Baseline & Constrained)**:
   - *Baseline*: Unconstrained depth (`max_depth=None`, `min_samples_leaf=1`), resulting in severe overfitting ($99.98\%$ train accuracy, $187.8\text{ MB}$ artifact).
   - *Tuned*: Constrained depth (10–18), leaf size (10–30), and split thresholds (20–50), successfully regularizing the model.
3. **HistGradientBoostingClassifier**: Histogram-based gradient boosted decision trees with native missing value support and L2 regularization.

---

## 10. Hyperparameter Tuning Approach

Implemented in `src/tune.py`:
- Controlled parameter grid evaluated strictly on validation data.
- Monitored: Validation ROC-AUC, Accuracy, Sensitivity (Recall), F1-Score, Generalization Gap ($\text{AUC}_{\text{train}} - \text{AUC}_{\text{val}}$), and Model Artifact File Size.
- Optimal configuration selected based on highest validation discrimination and smallest overfitting gap.

---

## 11. Evaluation Metrics and Why They Matter

- **Accuracy**: Overall proportion of correct predictions. (Baseline context: dataset is $50\%$ balanced, so random guessing yields $50\%$).
- **Recall (Sensitivity)**: Proportion of actual CVD patients correctly detected: $\frac{TP}{TP + FN}$. In medical screening, missing a positive patient (False Negative) can delay life-saving intervention.
- **Precision (Positive Predictive Value)**: Proportion of predicted CVD cases who actually have the disease: $\frac{TP}{TP + FP}$. Low precision leads to false alarms and unnecessary secondary diagnostic procedures.
- **F1-Score**: Harmonic mean of Precision and Recall.
- **ROC-AUC**: Area Under the Receiver Operating Characteristic curve. Measures the model's ability to rank positive cases higher than negative cases across all possible decision thresholds.
- **Specificity (True Negative Rate)**: Proportion of healthy individuals correctly identified: $\frac{TN}{TN + FP}$.
- **Balanced Accuracy**: Arithmetic mean of Sensitivity and Specificity.

---

## 12. Validation Results

Performance summary across candidate models on the **Validation Set ($N = 10,500$)**:

| Model | Val ROC-AUC | Val Accuracy | Val Recall | Val Precision | Val F1 | Train-Val Gap | Artifact Size |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression (Baseline)** | 0.7865 | 71.87% | 66.65% | 74.39% | 0.7031 | 0.0033 | 4.7 KB |
| **Logistic Regression (Tuned)** | 0.7871 | 71.77% | 66.48% | 74.32% | 0.7018 | 0.0032 | 4.9 KB |
| **Random Forest (Baseline - Overfitted)** | 0.7661 | 70.31% | 69.14% | 70.78% | 0.6995 | 0.2339 | 187.8 MB |
| **Random Forest (Tuned - Constrained)** | 0.7946 | 72.46% | 68.53% | 74.34% | 0.7132 | 0.0475 | 28.8 MB |
| **HistGradientBoosting (Champion)** | **0.7972** | **72.97%** | **68.80%** | **75.04%** | **0.7178** | **0.0125** | **0.39 MB** |

---

## 13. Decision Threshold Analysis

Evaluated in `src/threshold_analysis.py` on validation data for the champion model (**HistGradientBoosting**):

| Threshold | Recall (Sensitivity) | Precision (PPV) | Specificity (TNR) | False Negatives (FN) | False Positives (FP) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **0.35** | **84.45%** | 65.76% | 56.08% | **816** | 2,307 |
| **0.40** | **79.34%** | 69.18% | 64.69% | **1,084** | 1,855 |
| **0.45** | **74.21%** | 71.99% | 71.16% | 1,353 | 1,515 |
| **0.50** *(Default)* | **68.80%** | 75.04% | 77.14% | 1,637 | 1,201 |
| **0.55** | 63.58% | 77.76% | 81.84% | 1,911 | 954 |
| **0.60** | 58.76% | 79.79% | 85.13% | 2,164 | 781 |

**Clinical Trade-off**: Lowering the decision threshold from $0.50$ to $0.40$ captures **$553$ additional CVD cases** (reducing False Negatives from 1,637 to 1,084, increasing sensitivity from $68.8\%$ to $79.3\%$), at the cost of $654$ additional false positive alerts.

---

## 14. Selected Candidate and Justification

**Selected Champion**: `models/hist_gradient_boosting.joblib`
- **Highest Discrimination**: Achieved top validation ROC-AUC ($0.7972$) and accuracy ($72.97\%$).
- **Generalization**: Generalization gap is only $0.0125$, resolving the memorization issue of baseline Random Forest.
- **Efficiency**: Serialized artifact is only **$0.39\text{ MB}$**, offering rapid sub-millisecond inference and compact storage.

---

## 15. Project Structure

```
ml_cvd_70k/
├── README.md                                 # Main project documentation
├── requirements.txt                          # Pinned dependency manifest
├── data/
│   ├── processed/
│   │   ├── split_indices.joblib              # Persisted train/val/test row index mappings
│   │   └── split_metadata.json               # Sample counts and class balance statistics
│   └── raw/
│       └── cardio_train.csv                  # 70,000-record dataset (Kaggle sulianova)
├── docs/
│   ├── METHODOLOGY.md                        # Detailed end-to-end ML methodology
│   ├── MODEL_CARD.md                         # Standardized ML model card & limitations
│   ├── PROJECT_STRUCTURE.md                  # Comprehensive directory and file guide
│   └── TESTING.md                            # Testing strategy, test suites, and audit results
├── models/
│   ├── hist_gradient_boosting.joblib         # Champion model (0.39 MB)
│   ├── logistic_regression_baseline.joblib   # Baseline LR pipeline (4.7 KB)
│   ├── logistic_regression_tuned.joblib      # Tuned LR pipeline (4.9 KB)
│   ├── random_forest_baseline.joblib         # Baseline RF pipeline (187.8 MB)
│   └── random_forest_tuned.joblib            # Constrained RF pipeline (28.8 MB)
├── reports/
│   ├── baseline_comparison.csv               # Baseline evaluation table
│   ├── baseline_metrics.json                 # Baseline metric reports
│   ├── batch2_model_selection.json           # Batch 2 tuning log and selection record
│   ├── code_review_report.md                 # Complete code review audit
│   ├── data_leakage_audit.md                 # Formal zero-leakage verification audit
│   ├── metrics_verification.md               # Mathematical metric recomputation audit
│   ├── reproducibility_guide.md              # Environment & replication manual
│   ├── threshold_analysis.csv                # Threshold analysis across all models
│   ├── threshold_tradeoffs.png               # Threshold trade-off curve visualization
│   └── tuned_model_comparison.csv            # Final model comparison table
├── src/
│   ├── data_validation.py                    # Dataset validation script
│   ├── evaluate.py                           # Baseline evaluation script
│   ├── feature_engineering.py                # Derived clinical feature computation
│   ├── preprocessing.py                      # Outlier cleaning and NaN masking
│   ├── threshold_analysis.py                 # Decision threshold sweep script
│   ├── train.py                              # Baseline training script
│   └── tune.py                               # Hyperparameter tuning script
└── tests/
    ├── test_data_pipeline.py                 # 48 tests (Validation, Cleaning, Features)
    ├── test_data_splitting.py                # 7 tests (Leakage, Splitting, Exclusivity)
    └── test_model_pipeline.py                 # 40 tests (Loading, Shapes, Serialization)
```

---

## 16. Installation Instructions

```bash
# Clone the repository
git clone https://github.com/your-username/heartguard-ai.git
cd heartguard-ai

# Create and activate virtual environment
python3 -m venv ml_cvd_70k/.venv
source ml_cvd_70k/.venv/bin/activate

# Install dependencies
pip install -r ml_cvd_70k/requirements.txt
```

---

## 17. Reproduction Commands

```bash
# Run data validation
python ml_cvd_70k/src/data_validation.py

# Run feature engineering inspection
python ml_cvd_70k/src/feature_engineering.py

# Train baseline models (Batch 1)
python ml_cvd_70k/src/train.py

# Evaluate baseline models
python ml_cvd_70k/src/evaluate.py

# Run hyperparameter tuning & candidate selection (Batch 2)
python ml_cvd_70k/src/tune.py

# Run decision threshold analysis
python ml_cvd_70k/src/threshold_analysis.py
```

---

## 18. Testing Instructions

Run the complete automated test suite:

```bash
source ml_cvd_70k/.venv/bin/activate
pytest ml_cvd_70k/tests -v
```
*Result*: 95 automated tests covering data integrity, outlier handling, mathematical feature formulas, pipeline inference, missing value resilience, and zero data leakage.

---

## 19. Limitations

1. **Self-Reported Lifestyle Factors**: Behavioral features (`smoke`, `alco`, `active`) are binary self-reported flags that may carry subjective reporting bias.
2. **Missing Longitudinal Data**: The dataset contains single cross-sectional snapshots without multi-visit trajectories, ECG wave data, or laboratory lipid subfractions.
3. **Probability Calibration**: While HistGradientBoosting produces strong discrimination (ROC-AUC $0.7972$), raw probability calibration (Brier score, calibration curves) has not yet been demonstrated and must be formally assessed before clinical deployment.
4. **Geographic / Demographic Scope**: Data originates from an Eastern European population cohort; external generalization across diverse global ethnicities requires independent multi-center validation.

---

## 20. Research and Medical Disclaimer

> [!CAUTION]
> **Academic Disclaimer**: This software and associated machine learning models are designed, developed, and evaluated strictly for academic and educational research. They have **not been evaluated, cleared, or approved by the FDA, EMA, or any national health authority**. This software is **not intended to diagnose, cure, mitigate, treat, or prevent cardiovascular disease or any other medical condition**. Clinical decisions must always be made by licensed medical healthcare professionals based on formal clinical diagnostics.
