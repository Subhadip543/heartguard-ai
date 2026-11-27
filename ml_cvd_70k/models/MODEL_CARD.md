# HeartGuard AI — Model Card: HistGradientBoosting Champion

**Model Identity**: HeartGuard AI Binary Classification Pipeline (`cardio` Target)  
**Model Architecture**: Scikit-Learn Pipeline (`ColumnTransformer` + `HistGradientBoostingClassifier`)  
**Version**: `1.0.0` (Frozen Champion Artifact)  
**Artifact Path**: `models/hist_gradient_boosting.joblib`  
**Artifact SHA-256**: `f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d`  
**Decision Threshold**: $\tau = 0.50$ (Locked)  
**Status**: Educational & Academic Research Prototype  

---

## 1. Executive Summary & Champion Selection Rationale

The frozen champion model is a histogram-based gradient-boosted decision tree ensemble (`HistGradientBoostingClassifier`) trained on the Kaggle Cardiovascular Disease dataset ($N = 70,000$). 

During multi-batch evaluation (Batch 1 baseline benchmarking, Batch 2 hyperparameter tuning, Batch 3A calibration assessment, Batch 3B explainability analysis, Batch 3C robustness testing, and Batch 3D held-out test evaluation), this configuration was selected as the champion based on four primary empirical criteria:

1. **Discrimination on Validation Data**: Achieved validation ROC-AUC of **0.7972** and accuracy of **72.97%**, outperforming Logistic Regression (ROC-AUC: 0.7937, Accuracy: 72.84%) and unregularized Random Forest (which exhibited training overfit with validation ROC-AUC: 0.7788).
2. **Empirical Probability Calibration**: Produced empirical calibration out of the box (Validation ECE = **0.0051**, Calibration Slope = **1.0049**, Intercept = **0.0026**). Post-hoc recalibration (Platt scaling / Sigmoid and Isotonic regression) failed to improve calibration and increased Brier loss, leading to the deliberate selection of the uncalibrated champion. The production inference engine uses this uncalibrated champion directly and outputs model-estimated probabilities without post-hoc scaling.
3. **Generalization Stability Across Splits**: Demonstrated an observed discrimination difference between the validation partition (used during model tuning and selection, $N=10,500$) and the unblinded held-out test partition (evaluated once under authorization lock, $N=10,500$):
   $$\Delta_{\text{ROC-AUC}} = -0.0043 \quad (95\%\text{ joint bootstrap CI: } [-0.0158, +0.0073], \text{spans zero})$$
   All 10 validation-versus-test performance metric deltas span zero, indicating that observed differences are not statistically distinguishable from zero at $\alpha = 0.05$ under this resampling procedure. These confidence intervals do not prove equivalence, nor do they establish the complete absence of generalization decay or leakage (failure to reject the null is not proof of absence).
4. **Computational Footprint**: Serialized artifact footprint of **400.5 KB** (compared to 188 MB for Random Forest), supporting low-latency CPU inference (< 5 ms per sample).

---

## 2. Model Architecture & Pipeline Specifications

The champion model is encapsulated within a self-contained Scikit-Learn `Pipeline` consisting of two primary stages:

```mermaid
flowchart LR
    A["Raw Input Record<br/>(11 Base Features)"] --> B["Inference Validation & Normalization<br/>(Age years/days, Type checks)"]
    B --> C["Physiological Cleaning<br/>(Out-of-range BP/Ht/Wt set to NaN)"]
    C --> D["Feature Engineering<br/>(BMI, Pulse Pressure, MAP)"]
    D --> E["Pipeline ColumnTransformer<br/>• Numerical: Median Imputer<br/>• Nominal: Most Frequent + OHE"]
    E --> F["HistGradientBoostingClassifier<br/>(120 trees, max_depth=5)"]
    F --> G["Model-Estimated Probability P(cardio=1)<br/>Binary Classification at tau=0.50"]
```

### 2.1 Preprocessing (`ColumnTransformer`)
- **Numerical Pipeline** (`num`): 13 continuous, ordinal, and binary features are processed with `SimpleImputer(strategy="median")`. Median statistics were calculated strictly on the training partition ($N=49,000$):
  - `age`: 53.93 years
  - `height`: 165.0 cm
  - `weight`: 72.0 kg
  - `ap_hi`: 120.0 mmHg
  - `ap_lo`: 80.0 mmHg
  - `bmi`: 26.40 $\text{kg/m}^2$
  - `pulse_pressure`: 40.0 mmHg
  - `map`: 93.33 mmHg
  - `cholesterol`: 1.0
  - `gluc`: 1.0
  - `smoke`: 0.0
  - `alco`: 0.0
  - `active`: 1.0
- **Categorical Pipeline** (`cat`): 1 nominal feature (`gender`) is processed with `SimpleImputer(strategy="most_frequent")` followed by `OneHotEncoder(drop="if_binary", handle_unknown="ignore")`.
- **Target Leakage Quarantine**: Imputers were fitted exclusively on training data. Held-out test records were isolated until explicit Batch 3D unblinding.

### 2.2 Hyperparameters
```json
{
  "loss": "log_loss",
  "learning_rate": 0.05,
  "max_iter": 120,
  "max_depth": 5,
  "max_leaf_nodes": 31,
  "min_samples_leaf": 40,
  "l2_regularization": 2.0,
  "early_stopping": "auto",
  "validation_fraction": 0.1,
  "n_iter_no_change": 10,
  "random_state": 42
}
```

---

## 3. Feature Schema & Engineering

### 3.1 Input Features (11 features)

| Feature | Type | Units / Encoding | Valid Physiological Domain | Description |
| :--- | :--- | :--- | :--- | :--- |
| `age` | Float / Int | Years (18–120) or Days (>120) | $[18.0, 120.0]$ years | Subject age. Inputs $>120$ are converted via $\text{age} / 365.25$. Required. |
| `gender` | Categorical | $1 = \text{Female coding}, 2 = \text{Male coding}$ | $\{1, 2\}$ | Demographic gender coding in dataset. Required. |
| `height` | Float / Optional | Centimeters (cm) | $[120.0, 220.0]$ | Standing height. Values outside range or null are imputed with median. |
| `weight` | Float / Optional | Kilograms (kg) | $[30.0, 250.0]$ | Body weight. Values outside range or null are imputed with median. |
| `ap_hi` | Float / Optional | mmHg | $[70.0, 250.0]$ | Systolic blood pressure (SBP). Out-of-range or null imputed with median. |
| `ap_lo` | Float / Optional | mmHg | $[40.0, 150.0]$ | Diastolic blood pressure (DBP). Out-of-range or null imputed with median. |
| `cholesterol` | Ordinal | 1: Normal, 2: Above, 3: Well Above | $\{1, 2, 3\}$ | Total cholesterol tier. Required. |
| `gluc` | Ordinal | 1: Normal, 2: Above, 3: Well Above | $\{1, 2, 3\}$ | Fasting blood glucose tier. Required. |
| `smoke` | Binary | 0: Non-smoker, 1: Smoker | $\{0, 1\}$ | Self-reported smoking status. Required. |
| `alco` | Binary | 0: Non-drinker, 1: Drinker | $\{0, 1\}$ | Self-reported alcohol intake status. Required. |
| `active` | Binary | 0: Inactive, 1: Active | $\{0, 1\}$ | Self-reported physical activity status. Required. |

### 3.2 Derived Features & Physiological Cleaning (3 features)

1. **Body Mass Index ($\text{BMI}$)**:
   $$\text{BMI} = \frac{\text{weight}}{(\text{height} / 100)^2} \quad [\text{kg/m}^2]$$
2. **Pulse Pressure ($\text{PP}$)**:
   $$\text{PP} = \text{ap\_hi} - \text{ap\_lo} \quad [\text{mmHg}]$$
3. **Mean Arterial Pressure ($\text{MAP}$)**:
   $$\text{MAP} = \frac{\text{ap\_hi} + 2 \cdot \text{ap\_lo}}{3} \quad [\text{mmHg}]$$

**Data Cleaning & Imputation Protocol**:
- If `height` $\notin [120, 220]$ or null: set to `NaN` $\implies$ pipeline imputes 165.0 cm.
- If `weight` $\notin [30, 250]$ or null: set to `NaN` $\implies$ pipeline imputes 72.0 kg.
- If `ap_hi` $\notin [70, 250]$ or null: set to `NaN` $\implies$ pipeline imputes 120.0 mmHg.
- If `ap_lo` $\notin [40, 150]$ or null: set to `NaN` $\implies$ pipeline imputes 80.0 mmHg.
- If $\text{ap\_hi} \le \text{ap\_lo}$: both $\text{ap\_hi}$ and $\text{ap\_lo}$ are set to `NaN` (unpaired anomalous readings).
- Derived features computed on missing measurements yield `NaN` and are imputed with training medians ($\text{BMI} = 26.40, \text{PP} = 40.0, \text{MAP} = 93.33$).

### 3.3 Pipeline Feature Ordering (14 features)
The trained scikit-learn pipeline requires exact input column ordering:
`['age', 'gender', 'height', 'weight', 'ap_hi', 'ap_lo', 'cholesterol', 'gluc', 'smoke', 'alco', 'active', 'bmi', 'pulse_pressure', 'map']`.

---

## 4. Empirical Performance Summary

### 4.1 Validation vs Held-Out Test Evaluation

The held-out test partition ($N = 10,500$ records, 5,253 negative, 5,247 positive, prevalence 49.97%) was unblinded and evaluated exactly once under execution lock (ID: `7bf07a6c-8e77-42e9-a6b1-ff23f7072939`). The validation partition ($N = 10,500$) was previously used during model tuning, calibration analysis, and threshold selection.

| Metric | Validation Set ($N=10,500$) | Held-Out Test Set ($N=10,500$) | Test 95% Bootstrap CI | $\Delta_{\text{Test} - \text{Val}}$ [95% CI] | Spans Zero? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ROC-AUC** | 0.7972 | **0.7929** | $[0.7842, 0.8016]$ | $-0.0043$ $[-0.0158, +0.0073]$ | **Yes** |
| **PR-AUC** | 0.7847 | **0.7782** | $[0.7661, 0.7904]$ | $-0.0065$ $[-0.0248, +0.0109]$ | **Yes** |
| **Accuracy ($\tau=0.50$)** | 72.97% | **72.77%** | $[71.91\%, 73.62\%]$ | $-0.20\%$ $[-1.40\%, +0.98\%]$ | **Yes** |
| **Balanced Accuracy** | 72.97% | **72.77%** | $[71.89\%, 73.63\%]$ | $-0.20\%$ $[-1.41\%, +1.02\%]$ | **Yes** |
| **Sensitivity (Recall)** | 68.80% | **68.21%** | $[66.88\%, 69.56\%]$ | $-0.59\%$ $[-2.39\%, +1.26\%]$ | **Yes** |
| **Specificity** | 77.14% | **77.33%** | $[76.26\%, 78.50\%]$ | $+0.19\%$ $[-1.45\%, +1.84\%]$ | **Yes** |
| **Precision (PPV)** | 75.04% | **75.03%** | $[73.89\%, 76.27\%]$ | $-0.01\%$ $[-1.67\%, +1.85\%]$ | **Yes** |
| **F1-Score** | 0.7178 | **0.7146** | $[0.7040, 0.7250]$ | $-0.0033$ $[-0.0174, +0.0119]$ | **Yes** |
| **Brier Score** | 0.1828 | **0.1844** | $[0.1806, 0.1882]$ | $+0.0015$ $[-0.0037, +0.0066]$ | **Yes** |
| **Log Loss** | 0.5460 | **0.5501** | $[0.5412, 0.5592]$ | $+0.0041$ $[-0.0083, +0.0162]$ | **Yes** |

### 4.2 Held-Out Test Confusion Matrix ($\tau = 0.50$)

| Observed \ Predicted | Predicted Class 0 (Negative) | Predicted Class 1 (Positive) | Total |
| :--- | :--- | :--- | :--- |
| **True Class 0 (cardio=0)** | **4,062** (True Negative) | **1,191** (False Positive) | 5,253 |
| **True Class 1 (cardio=1)** | **1,668** (False Negative) | **3,579** (True Positive) | 5,247 |
| **Total** | 5,730 | 4,770 | 10,500 |

- False Positive Rate ($\text{FPR}$): $22.67\%$
- False Negative Rate ($\text{FNR}$): $31.79\%$
- Positive Likelihood Ratio ($\text{LR}^+$): $3.01$
- Negative Likelihood Ratio ($\text{LR}^-$): $0.41$
- Confusion Matrix Odds Ratio ($\text{OR}$): $7.32$ (descriptive 2x2 contingency table statistic, not clinical diagnostic capability)

### 4.3 Probability Calibration Assessment
- **Calibration Slope**: $0.9967$ (ideal = $1.0000$)
- **Calibration Intercept**: $-0.0012$ (ideal = $0.0000$)
- **Expected Calibration Error ($\text{ECE}_{10}$, quantile)**: $0.0068$ ($0.68\%$)
- **Maximum Calibration Error ($\text{MCE}_{10}$)**: $0.0150$ ($1.50\%$)

---

## 5. Subgroup Analysis & Empirical Limitations

> [!IMPORTANT]
> **Validation Split Subgroup Scope**: Detailed held-out test partition subgroup slice breakdowns were unavailable due to pipeline staging abort prior to table serialization. All subgroup discrimination and sensitivity figures cited below reflect empirical observations on the **Validation partition ($N = 10,500$)**, which was previously used for model development, hyperparameter selection, and threshold evaluation during Batch 2 and Batch 3. These findings reflect observational dataset characteristics and do not establish clinical parity, algorithmic fairness, or held-out test subgroup equivalence.

### 5.1 Age Cohort Operating Patterns (Validation Partition, $N=10,500$)
Robustness analysis in Batch 3C documented distinct operating patterns across age slices in the validation split (authoritative figures verified from `BATCH3C_ROBUSTNESS_METRICS.json` and `BATCH3C_SUBGROUP_METRICS.csv`):
- **Age < 45 ($N=1,576$, 30.65% prevalence)**: ROC-AUC = 0.8352, Recall = 54.45%, Specificity = 94.78%, Accuracy = 82.42%.
- **Age 45–49 ($N=1,786$, 44.46% prevalence)**: ROC-AUC = 0.7854, Recall = 58.31%, Specificity = 88.31%, Accuracy = 74.97%.
- **Age 50–54 ($N=2,432$, 45.76% prevalence)**: ROC-AUC = 0.7824, Recall = 59.66%, Specificity = 83.78%, Accuracy = 72.74%.
- **Age 55–59 ($N=2,789$, 56.22% prevalence)**: ROC-AUC = 0.7404, Recall = 67.92%, Specificity = 69.21%, Accuracy = 68.48%.
- **Age 60+ ($N=1,917$, 67.24% prevalence)**:
  - **Recall (Sensitivity)**: **89.60%** ($0.89604$, 95% CI: $[87.95\%, 91.25\%]$)
  - **Specificity**: **30.25%** ($0.30255$, 95% CI: $[26.88\%, 33.50\%]$)
  - **Balanced Accuracy**: $59.93\%$ | **Accuracy**: $70.16\%$ | **ROC-AUC**: $0.7140$
  - **Observational Dynamic**: Due to the higher prior prevalence ($67.24\%$) in the older cohort in this dataset, fixed threshold classification produces high sensitivity accompanied by substantial false-positive rate.
  - *Note on Sample Count*: $1,576 + 1,786 + 2,432 + 2,789 + 1,917 = 10,500$ validation records.

### 5.2 Demographic Gender Analysis (Validation Partition, $N=10,500$)
Evaluated on the validation split in Batch 3C:
- **Gender 1 (Female coding, $N=6,782$)**: ROC-AUC = **0.79385** (95% bootstrap CI: $[0.78346, 0.80381]$).
- **Gender 2 (Male coding, $N=3,718$)**: ROC-AUC = **0.80298** (95% bootstrap CI: $[0.78888, 0.81705]$).
- **Observed Difference ($\text{Gender 2} - \text{Gender 1}$)**: **+0.00912** (95% bootstrap CI: $[-0.00915, +0.02715]$, 1,000 valid replicates).
- **Statistical Interpretation**: Because the 95% bootstrap confidence interval includes zero, the observed difference is not statistically distinguishable from zero at $\alpha = 0.05$ under this resampling procedure. This finding reflects observational data characteristics and does **not** prove demographic equivalence, algorithmic fairness, or clinical parity (absence of evidence is not evidence of absence).

### 5.3 Limitations
1. **Single Observational Cohort**: The model was trained and evaluated on an observational dataset from a single population. Generalizability across varied ethnicities, healthcare systems, and geographies has not been established.
2. **Self-Reported Lifestyle Factors**: Smoking, alcohol consumption, and physical activity are binary self-reports susceptible to recall bias and underreporting.
3. **Static Cross-Sectional Data**: The dataset lacks longitudinal trajectories, medication history (e.g., antihypertensive or lipid-lowering therapies), and clinical biomarker depth (e.g., HbA1c, LDL-C, troponin).
4. **Frozen Threshold**: $\tau = 0.50$ is locked for general classification balance on this dataset; modifying classification thresholds involves trade-offs between false positives and false negatives.

---

## 6. Intended Use & Regulatory Status

### 6.1 Intended Use
- Educational demonstration of machine learning engineering, leakage-free pipelines, and empirical evaluation protocols.
- Academic research into tabular classification, feature interpretability, and probability calibration.

### 6.2 Out-of-Scope & Prohibited Uses
- Direct clinical diagnosis, medical triage, or critical care decision-making.
- Autonomous prescription, dosing, or withdrawal of cardiovascular medications.
- Standalone self-diagnosis without medical oversight.

---

## 7. Medical Disclaimer

> [!CAUTION]
> **RESEARCH PROTOTYPE ONLY — NOT FOR CLINICAL USE**
>
> HeartGuard AI is an academic research demonstration developed for educational purposes. It has not been evaluated, approved, or cleared by the U.S. FDA, EMA, or any national health authority. Model predictions reflect statistical associations within a specific observational dataset and must never supersede professional medical judgment, laboratory confirmation, or established clinical guidelines.
