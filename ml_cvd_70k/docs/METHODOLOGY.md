# HeartGuard AI — End-to-End Machine Learning Methodology

This document outlines the theoretical justification, design decisions, and computational implementation of every stage in the HeartGuard AI machine learning pipeline (`ml_cvd_70k`).

---

## 1. Data Ingestion & Schema Specification

### Why Necessary
Machine learning pipelines deployed in healthcare environments require strict schema consistency. Silent column drift, delimiter mismatches, or unexpected data types can corrupt feature arrays or cause silent prediction failures.

### Implementation
- The raw dataset (`cardio_train.csv`) is read as a semicolon-delimited (`sep=';'`) table.
- Raw schema consists of 13 columns:
  - 1 unique patient identifier (`id`)
  - 11 initial predictor attributes (`age`, `gender`, `height`, `weight`, `ap_hi`, `ap_lo`, `cholesterol`, `gluc`, `smoke`, `alco`, `active`)
  - 1 binary prediction target (`cardio`).

---

## 2. Data Validation

### Why Necessary
Automated data validation prevents invalid or corrupted data from poisoning the model training and evaluation phases.

### Implementation (`src/data_validation.py`)
1. **Column Schema Check**: Verifies presence of all 13 expected columns. Any missing column aborts ingestion. Unexpected columns are flagged.
2. **Missing Value Screening**: Confirms that raw records arrive without null values before domain-specific outlier filtering.
3. **Primary Key Uniqueness**: Confirms that the `id` column contains 70,000 unique records without duplicate entries.
4. **Discrete Value Set Validation**: Confirms categorical and binary indicators lie within clinical ranges:
   $$\text{gender} \in \{1, 2\}, \quad \text{cholesterol} \in \{1, 2, 3\}, \quad \text{gluc} \in \{1, 2, 3\}$$
   $$\text{smoke} \in \{0, 1\}, \quad \text{alco} \in \{0, 1\}, \quad \text{active} \in \{0, 1\}, \quad \text{cardio} \in \{0, 1\}$$
5. **Lifespan Boundary Validation**: Verifies that age in days falls strictly between 0 and $365 \times 120$ days.

---

## 3. Data Cleaning & Outlier Strategy

### Why Necessary
Medical datasets often contain data entry errors (e.g., swapped systolic/diastolic values, displaced decimal points, negative pressures). Deleting records containing outliers ("listwise deletion") introduces survivorship and selection bias, truncating patient representation and discarding valid attributes.

### Implementation (`src/preprocessing.py`)
1. **Age Normalization**:
   $$\text{age}_{\text{years}} = \frac{\text{age}_{\text{days}}}{365.25}$$
   Accounting for leap years converts integer days into continuous clinical years.
2. **Biological Implausibility Masking**:
   Biologically impossible values are converted to missing values (`NaN`):
   - **Height**: Valid range $[120\text{ cm}, 220\text{ cm}]$ ($53$ invalid records). Extreme values outside this range represent logging anomalies.
   - **Weight**: Valid range $[30\text{ kg}, 250\text{ kg}]$ ($7$ invalid records).
   - **Systolic Blood Pressure (SBP)**: Valid range $[70\text{ mmHg}, 250\text{ mmHg}]$ ($229$ invalid records).
   - **Diastolic Blood Pressure (DBP)**: Valid range $[40\text{ mmHg}, 150\text{ mmHg}]$ ($1,034$ invalid records).
3. **Hemodynamic Consistency Filtering**:
   In human physiology, systolic pressure must exceed diastolic pressure ($\text{ap\_hi} > \text{ap\_lo}$). A recorded relationship where $\text{ap\_hi} \le \text{ap\_lo}$ ($1,236$ records) represents either inverted sensor leads or corrupted logging. When this occurs, neither reading can be trusted as a valid paired measurement; both are converted to `NaN`.
4. **ID Exclusion**: Patient `id` is an administrative artifact and is dropped from all model inputs.

---

## 4. Missing-Value Imputation Strategy

### Why Necessary
Estimators such as Logistic Regression and standard Random Forests cannot process `NaN` values directly.

### Implementation
- **Numerical Features**: Imputed using median imputation (`SimpleImputer(strategy='median')`). Medians are preferred over means because continuous biometric variables (e.g., blood pressure, weight) exhibit right-skewed distributions.
- **Nominal Features**: Imputed using most frequent mode (`SimpleImputer(strategy='most_frequent')`).
- **Leakage Prevention**: Imputers are fitted exclusively on the training split ($N = 49,000$). Learned training medians are applied to validation and test data without re-estimation.

---

## 5. Feature Engineering

### Why Necessary
Raw physiological readings provide isolated metrics. Deriving composite clinical indicators captures complex hemodynamics and body habitus directly in the input feature space.

### Implementation (`src/feature_engineering.py`)
1. **Body Mass Index (BMI)**:
   $$\text{BMI} = \frac{\text{weight (kg)}}{(\text{height (m)})^2}$$
   Standard measure of adiposity and nutritional status.
2. **Pulse Pressure (PP)**:
   $$\text{PP} = \text{ap\_hi} - \text{ap\_lo}$$
   Quantifies vascular compliance and arterial stiffness. Elevated pulse pressure ($> 60\text{ mmHg}$) is an independent clinical risk factor for adverse cardiovascular events.
3. **Mean Arterial Pressure (MAP)**:
   $$\text{MAP} \approx \frac{\text{ap\_hi} + 2 \cdot \text{ap\_lo}}{3}$$
   Approximates the time-weighted average pressure profile during the cardiac cycle, measuring organ perfusion.

---

## 6. Feature Encoding & Scaling

### Why Necessary
1. **Categorical Encoding**: In the raw data, `gender` is coded as `1` (female) and `2` (male). Treating these numerical codes directly in linear or distance-based models implicitly assumes an ordinal relationship ($2 > 1$). `gender` is encoded via `OneHotEncoder(drop='if_binary')`, creating a single dummy indicator `gender_2` and eliminating multicollinearity.
2. **Feature Scaling**: Linear models with L2 regularization penalize coefficient magnitude equally. Unscaled features with large numerical ranges (e.g., `ap_hi` ranging from 70 to 250) would dominate features with small numerical ranges (e.g., binary indicators or glucose). Continuous features are scaled to zero mean and unit variance ($\mu = 0, \sigma = 1$) via `StandardScaler()`. Decision-tree models (Random Forest, HistGradientBoosting) are scale-invariant and do not require standardization.

---

## 7. Dataset Partitioning & Leakage Prevention

### Why Necessary
Evaluating models on data seen during training or tuning leads to optimistic bias and failure on real-world test sets.

### Implementation (`src/train.py`)
- Stratified partitioning preserves the exact ~50% CVD target ratio across all subsets:
  - **Training Set ($70\%$, $49,000$ samples)**: Used exclusively for fitting transformers and estimator weights.
  - **Validation Set ($15\%$, $10,500$ samples)**: Used exclusively for hyperparameter tuning, model comparison, and decision threshold sweeps.
  - **Held-Out Test Set ($15\%$, $10,500$ samples)**: Strictly isolated. It is never used in fitting, feature scaling, model selection, or documentation examples.

---

## 8. Model Training, Selection & Tuning

### Why Necessary
Comparing multiple model paradigms identifies the optimal trade-off between bias, variance, interpretability, and computational complexity.

### Implementation (`src/tune.py`)
1. **Logistic Regression**: Linear baseline with L1/L2 penalties. Provides high interpretability and minimal overfitting, but cannot naturally capture non-linear feature interactions without explicit polynomial expansion.
2. **Random Forest Classifier**: Ensemble of bagged decision trees. Unconstrained baselines memorized individual training rows ($99.98\%$ train accuracy, $187.8\text{ MB}$ size). Constraining tree depth to 14 and minimum leaf size to 10 (with split threshold of 20) eliminated memorization, increasing validation ROC-AUC from $0.7661$ to $0.7946$ and reducing artifact size to $28.8\text{ MB}$.
3. **HistGradientBoostingClassifier**: Histogram-based gradient boosted decision trees. Discretizes continuous numerical features into 256 integer bins, allowing rapid training, native missing value handling, and low memory usage ($0.39\text{ MB}$). Achieved the highest validation ROC-AUC ($0.7972$) and accuracy ($72.97\%$).

---

## 9. Decision Threshold Analysis

### Why Necessary
Standard binary classifiers default to an arbitrary 0.50 probability threshold ($\hat{y} = 1 \iff \hat{p} \ge 0.50$). In medical screening, missing a disease case (False Negative) has far more severe clinical consequences than a false alarm (False Positive).

### Implementation (`src/threshold_analysis.py`)
Thresholds $0.35, 0.40, 0.45, 0.50, 0.55, 0.60$ were evaluated on validation data:
- At threshold $0.50$: Sensitivity is $68.80\%$, with $1,637$ False Negatives.
- At threshold $0.40$: Sensitivity increases to $79.34\%$, reducing False Negatives to $1,084$ (capturing $553$ additional CVD patients).
- At threshold $0.35$: Sensitivity reaches $84.45\%$, reducing False Negatives to $816$.
- *Trade-off*: Increasing sensitivity increases False Positives (from $1,201$ at $0.50$ to $2,307$ at $0.35$). The optimal threshold cannot be declared universally; it must be chosen based on an institutional clinical cost matrix.

---

## 10. Model Persistence

### Why Necessary
Deployable machine learning requires self-contained pipeline artifacts that ingest raw patient inputs and output predictions without relying on external pre-transformation scripts.

### Implementation
Models are serialized using `joblib` inside `models/`. Each saved artifact packages:
1. Column selection and feature routing.
2. Median/most-frequent imputers.
3. Encoders and standardizers.
4. Fitted estimator weights.
Loading the pipeline allows calling `.predict(raw_X)` directly on new patient records.
