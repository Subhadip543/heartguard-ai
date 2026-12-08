# HeartGuard AI — Batch 3C: Robustness and Generalization Analysis Report

**Executive Summary:**  
This technical report documents the empirical evaluation of the **Robustness and Generalization Analysis (Batch 3C)** for the champion `HistGradientBoostingClassifier` on the Kaggle Cardiovascular Disease dataset ($N = 70,000$). The objective of this phase is an exhaustive, scientifically cautious assessment of the frozen champion's behavior across demographic subgroups, clinical data slices, synthetic missingness, and measurement perturbations on the untouched validation partition ($N = 10,500$). The held-out test partition ($N = 10,500$) remained strictly isolated throughout all experiments: while test row indices may exist in split metadata, test records were excluded from feature engineering, model evaluation, and robustness analysis, and their feature and target data were not materialized by the train-validation loader. Across all evaluations, the champion pipeline exhibited consistent discrimination (Overall Validation ROC-AUC = $0.7972$, Balanced Accuracy = $72.97\%$). Direct bootstrap resampling for between-group discrimination disparity yielded an observed difference of $\Delta = +0.00912$ with a 95% bootstrap confidence interval of $[-0.00915, +0.02715]$, which spans zero. In the 60+ age group, an observed prediction pattern of high recall ($89.60\%$) and low specificity ($30.25\%$) was documented and analyzed. The model is an academic research prototype; external clinical generalization has not been established.

---

## 1. Project Context & Objectives

- **Target Champion Model**: `HistGradientBoostingClassifier` (`models/hist_gradient_boosting.joblib`)
- **Evaluation Partition**: Strictly the untouched validation split ($N = 10,500$; $5,253$ class 0, $5,247$ class 1).
- **Held-Out Test Isolation**: Test row indices may exist in split metadata (`split_indices.joblib`), but test records were strictly excluded from feature engineering, model evaluation, and robustness analysis; their feature and target data were not materialized by the train-validation loader.
- **Execution Timestamp**: 2026-11-24 18:31:37 IST
- **Decision Threshold**: Uniform primary threshold of $0.50$ across all segments (no subgroup-specific optimization).
- **Core Objectives**:
  1. **Subgroup Performance**: Quantify performance across gender and age groups with 95% bootstrap confidence intervals.
  2. **Direct Between-Group Difference**: Calculate a direct bootstrap CI for ROC-AUC difference [Gender 2 - Gender 1] rather than relying on overlapping marginal CIs.
  3. **Performance Stability**: Evaluate consistency across demographic and laboratory segments (cholesterol, glucose).
  4. **Sensitivity Analysis**: Measure pipeline resilience to missing features and empirical percentile perturbations with derived-feature coupling.
  5. **Error Analysis**: Characterize False Positives ($N = 1,201$) and False Negatives ($N = 1,637$) through feature profile comparisons.
  6. **Generalization Assessment**: Formalize dataset limitations, ethnic applicability, and boundaries between internal validation and external clinical utility.

---

## 2. Methodology & Technical Architecture

The Batch 3C architecture is partitioned into three analysis modules and two dedicated test suites:

```
                          ┌────────────────────────────────────────────────────────┐
                          │   Champion HistGradientBoosting Pipeline (Untouched)   │
                          └────────────────────────────────────────────────────────┘
                                                     │
                 ┌───────────────────────────────────┼───────────────────────────────────┐
                 ▼                                   ▼                                   ▼
   ┌───────────────────────────┐       ┌───────────────────────────┐       ┌───────────────────────────┐
   │ Subgroup & Stability      │       │ Missingness & Perturb     │       │ Validation Error Analysis │
   │ (subgroup_analysis.py)    │       │ Sensitivity (robustness)  │       │ (error_analysis.py)       │
   ├───────────────────────────┤       ├───────────────────────────┤       ├───────────────────────────┤
   │ • Gender 1 & Gender 2     │       │ • 14 Single-Feature NaNs  │       │ • Quadrant Counts (TP,TN, │
   │ • Direct Bootstrap Diff   │       │ • 4 SBP Missingness Cases │       │   FP, FN)                 │
   │ • 5 Age Groups (<45 to 60)│       │ • Recomputed Derived Feat │       │ • Feature Mean/Medians    │
   │ • Chol & Gluc Segments    │       │ • Percentiles & Steps     │       │ • Subgroup Error Rates    │
   │ • 1,000 Bootstrap 95% CIs │       │ • BP Inversion & Preproc  │       │ • Dataset Label Context   │
   │ • Strict Validation Only  │       │ • Strict Copy Immutability│       │ • Age 60+ Joint Modeling  │
   └───────────────────────────┘       └───────────────────────────┘       └───────────────────────────┘
```

- **Data Loader & Test Isolation**: Loaded strictly via `get_train_val_splits()` in `src/train.py` using row-selective streaming. While test row indices may exist in split metadata (`split_indices.joblib`), test records were excluded from feature engineering, model evaluation, and robustness analysis; their feature and target data were not materialized by the train-validation loader.
- **Statistical Uncertainty**: Metric confidence intervals were computed via 1,000 deterministic bootstrap resamples (`random_state=42`) using the empirical percentile method ($\alpha = 0.05$).
- **Derived Feature Coupling**: Whenever continuous measurements (`weight`, `height`, `ap_hi`, `ap_lo`) are perturbed, all dependent derived features (`bmi`, `pulse_pressure`, `map`) are recomputed to maintain mathematical coupling.
- **Immutability Assurance**: All sensitivity experiments operated on deep copies of `X_val`; the original validation data and model artifacts were unmutated.

---

## 3. Subgroup Performance Analysis

Generated figure: [BATCH3C_SUBGROUP_PERFORMANCE.png](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3C_SUBGROUP_PERFORMANCE.png)  
Detailed table: [BATCH3C_SUBGROUP_METRICS.csv](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3C_SUBGROUP_METRICS.csv)

Validation performance across demographic subgroups evaluated at the fixed threshold of $0.50$:

| Subgroup | Sample Size ($N$) | Prevalence (%) | Accuracy (95% CI) | Balanced Acc (95% CI) | ROC-AUC (95% CI) | Recall (95% CI) | Precision (95% CI) | Specificity (95% CI) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Validation Records** | 10,500 | 50.0% | $0.7297$ [0.7209, 0.7376] | $0.7297$ [0.7208, 0.7378] | **$0.7972$** [0.7893, 0.8046] | $0.6880$ [0.6757, 0.6992] | $0.7504$ [0.7375, 0.7617] | $0.7714$ [0.7603, 0.7822] |
| **Gender 1 (Female Coding)** | 6,782 | 49.3% | $0.7257$ [0.7148, 0.7361] | $0.7252$ [0.7143, 0.7353] | **$0.7938$** [0.7835, 0.8038] | $0.6859$ [0.6706, 0.7007] | $0.7394$ [0.7243, 0.7551] | $0.7645$ [0.7510, 0.7783] |
| **Gender 2 (Male Coding)** | 3,718 | 51.1% | $0.7370$ [0.7235, 0.7510] | $0.7380$ [0.7247, 0.7518] | **$0.8030$** [0.7889, 0.8171] | $0.6917$ [0.6700, 0.7114] | $0.7704$ [0.7504, 0.7898] | $0.7843$ [0.7658, 0.8025] |
| Age <45 | 1,576 | 30.6% | $0.8242$ [0.8039, 0.8426] | $0.7462$ [0.7216, 0.7692] | **$0.8352$** [0.8111, 0.8602] | $0.5445$ [0.4970, 0.5904] | $0.8219$ [0.7801, 0.8660] | $0.9478$ [0.9344, 0.9617] |
| Age 45-49 | 1,786 | 44.5% | $0.7497$ [0.7301, 0.7699] | $0.7331$ [0.7144, 0.7538] | **$0.7854$** [0.7642, 0.8064] | $0.5831$ [0.5502, 0.6177] | $0.7996$ [0.7637, 0.8319] | $0.8831$ [0.8613, 0.9034] |
| Age 50-54 | 2,432 | 45.8% | $0.7274$ [0.7109, 0.7451] | $0.7172$ [0.7010, 0.7341] | **$0.7824$** [0.7649, 0.8004] | $0.5966$ [0.5689, 0.6265] | $0.7563$ [0.7281, 0.7821] | $0.8378$ [0.8182, 0.8571] |
| Age 55-59 | 2,789 | 56.2% | $0.6848$ [0.6687, 0.7017] | $0.6856$ [0.6696, 0.7024] | **$0.7404$** [0.7215, 0.7573] | $0.6792$ [0.6573, 0.7012] | $0.7391$ [0.7187, 0.7605] | $0.6921$ [0.6685, 0.7182] |
| Age 60+ | 1,917 | 67.2% | $0.7016$ [0.6813, 0.7209] | $0.5993$ [0.5803, 0.6182] | **$0.7140$** [0.6887, 0.7385] | $0.8960$ [0.8795, 0.9125] | $0.7250$ [0.7029, 0.7461] | $0.3025$ [0.2688, 0.3350] |

### 3.1 Direct Gender Discrimination Comparison:
To evaluate discrimination disparity between gender groups rigorously, we implemented an independent within-group bootstrap resampling procedure:
- **Resampling Procedure**: $N_1 = 6,782$ records resampled with replacement for Gender 1, and $N_2 = 3,718$ records resampled independently with replacement for Gender 2 over 1,000 iterations (`random_state=42`).
- **Observed Difference**: $\Delta_{\text{obs}} = \text{ROC-AUC}(\text{gender}=2) - \text{ROC-AUC}(\text{gender}=1) = +0.00912$
- **95% Bootstrap Confidence Interval**: $[-0.00915, +0.02715]$
- **Valid Bootstrap Replicates**: 1000 / 1000
- **Scientific Interpretation**: Because the 95% bootstrap confidence interval includes zero, the observed discrimination difference is not statistically distinguishable from zero at $\alpha = 0.05$ under this resampling model. However, failing to reject a null difference does not establish demographic equivalence, algorithmic fairness, or clinical parity.

### 3.2 Observed Age Subgroup Prediction Pattern:
- **Younger Records (`<45`)**: Prevalence is $30.65\%$ ($483 / 1,576$). At threshold $0.50$, the model achieves $94.79\%$ specificity and $82.19\%$ precision, but modest recall ($54.45\%$, $263 / 483$).
- **Older Records (`60+`)**: Prevalence is $67.24\%$ ($1,289 / 1,917$). At threshold $0.50$, the model achieves $89.60\%$ recall ($1,155 / 1,289$) but $30.25\%$ specificity, generating $438$ false positives out of $628$ actual negatives. In this group, the empirical mean predicted probability of dataset class 1 is $0.6758$, and 83.10% of records ($1,593 / 1,917$) receive predicted probability $\ge 0.50$.
- **Methodological Framing**: This is an observed prediction pattern of the trained model at threshold $0.50$. It is **not** attributable to prevalence alone, nor can it be attributed to specific isolated tree splits without broader joint feature context. The uniform decision threshold ($0.50$) and the empirical age and covariate distributions across older validation records jointly produce higher predicted probabilities for this cohort.

---

## 4. Performance Stability Across Data Segments

Validation stability was evaluated across demographic and laboratory biomarker tiers:

| Dimension | Segment | Sample Size ($N$) | Prevalence (%) | ROC-AUC | Balanced Accuracy | Recall | Precision | Specificity |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cholesterol** | Cholesterol 1 (Normal) | 7,927 | 43.9% | $0.7869$ | $0.7131$ | $0.5936$ | $0.7353$ | $0.8326$ |
| **Cholesterol** | Cholesterol 2 (Above Normal) | 1,368 | 61.5% | $0.7683$ | $0.6854$ | $0.7598$ | $0.7571$ | $0.6110$ |
| **Cholesterol** | Cholesterol 3 (Well Above) | 1,205 | 76.7% | $0.6303$ | $0.5408$ | $0.9784$ | $0.7820$ | $0.1032$ |
| **Glucose** | Glucose 1 (Normal) | 8,941 | 48.0% | $0.8015$ | $0.7331$ | $0.6632$ | $0.7564$ | $0.8031$ |
| **Glucose** | Glucose 2 (Above Normal) | 797 | 60.2% | $0.7594$ | $0.6932$ | $0.7333$ | $0.7619$ | $0.6530$ |
| **Glucose** | Glucose 3 (Well Above) | 762 | 62.6% | $0.6978$ | $0.6259$ | $0.8658$ | $0.7024$ | $0.3860$ |

### Methodological Caveat on Subgroup ROC-AUC:
In highly enriched subsets (e.g., `Cholesterol = 3` with $76.7\%$ prevalence), ROC-AUC drops to $0.6303$. This does **not** indicate that the model performs poorly for high-cholesterol patients; rather, because cholesterol is already fixed at its maximum value, the model cannot use cholesterol to discriminate within the subgroup, compressing predictive variance to blood pressure and age.

---

## 5. Systolic Blood-Pressure Missingness Investigation

To understand the interaction between missing raw measurements and derived features, we evaluated four distinct systolic blood pressure missingness conditions on all $10,500$ validation records:

| Evaluation Condition | Feature Setup | Mean Absolute $\Delta p$ | Mean Signed Shift | Median Absolute $\Delta p$ | Prediction Flips | Flip Rate (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Case 1: Missing `ap_hi` alone** | Derived features un-updated | **$0.1094$** | $-0.09572$ | $0.0222$ | 1,993 | **18.98%** |
| **Case 2: Missing `ap_hi` with derived NaNs** | `pulse_pressure` & `map` set to NaN | **$0.1302$** | $-0.09342$ | $0.0586$ | 2,265 | **21.57%** |
| **Case 3: Complete blood pressure group NaN** | All 4 BP features set to NaN | **$0.1308$** | $-0.09331$ | $0.0595$ | 2,271 | **21.63%** |
| **Case 4: Imputation experiment (`ap_hi = 120`)** | Derived features recomputed from 120/DBP | **$0.1181$** | $-0.09830$ | $0.0305$ | 2,126 | **20.25%** |

### Imputer Behavior Analysis:
1. **Case 1 (Missing `ap_hi` alone, un-updated derived)**: Setting `ap_hi` to NaN causes `SimpleImputer` to impute the training median ($120.0\text{ mmHg}$). However, `pulse_pressure` and `map` retain their values calculated from the original systolic measurement. This represents a feature-consistency issue where the feature vector contains mutually inconsistent measurements, rather than conventional train/test data leakage. Because `pulse_pressure` and `map` still reflect the original systolic measurement, the model retains access to systolic information, resulting in mean $|\Delta p| = 0.1094$ and 1,993 flips (18.98\%).
2. **Case 2 (Missing `ap_hi` with derived NaNs)**: Setting `ap_hi`, `pulse_pressure`, and `map` to NaN prevents this inconsistency. `SimpleImputer` independently replaces each with its training median ($120.0\text{ mmHg}$, $40.0\text{ mmHg}$, $93.33\text{ mmHg}$). This causes a larger mean $|\Delta p| = 0.1302$ and 2,265 flips (21.57\%).
3. **Case 3 (Complete blood pressure group NaN)**: Setting `ap_hi`, `ap_lo`, `pulse_pressure`, and `map` to NaN produces inputs that are mutually consistent at population medians ($120/80\text{ mmHg}$, $\text{PP}=40$, $\text{MAP}=93.33$). Outputs are numerically close to Case 2 (mean $|\Delta p| = 0.1308$, 2,271 flips); however, this similarity reflects the model's response to joint missingness under this specific perturbation and does not establish the general predictive importance or irrelevance of diastolic pressure.
4. **Case 4 (Fixed-value synthetic median imputation with recomputed derived)**: Setting `ap_hi` to the training cohort median ($120.0\text{ mmHg}$) and recomputing $\text{PP} = 120 - \text{ap\_lo}$ and $\text{MAP} = (120 + 2\cdot \text{ap\_lo})/3$ is evaluated strictly as a fixed-value synthetic imputation experiment (mean $|\Delta p| = 0.1181$, 2,126 flips), and must not be interpreted as a universally normal clinical baseline.

---

## 6. Full Missing-Value Sensitivity Analysis

Generated figure: [BATCH3C_SENSITIVITY_HEATMAP.png](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3C_SENSITIVITY_HEATMAP.png)  
Detailed table: [BATCH3C_SENSITIVITY_SUMMARY.csv](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3C_SENSITIVITY_SUMMARY.csv)

The frozen pipeline imputes missing numerical measurements using training medians and categorical inputs using most frequent values. Sensitivity to missingness was evaluated on all $10,500$ validation records:

| Feature Missing | Perturbation Type | Mean Absolute $\Delta p$ | Max Absolute $\Delta p$ | Mean Signed Shift | Flips Count | Prediction Flip Rate (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`age`** | single_feature_nan | $0.0592$ | $0.4099$ | $-0.01070$ | 858 | $8.2\%$ |
| **`gender`** | single_feature_nan | $0.0028$ | $0.0891$ | $+0.00143$ | 75 | $0.7\%$ |
| **`height`** | single_feature_nan | $0.0051$ | $0.1181$ | $+0.00210$ | 76 | $0.7\%$ |
| **`weight`** | single_feature_nan | $0.0104$ | $0.1579$ | $-0.00231$ | 150 | $1.4\%$ |
| **`ap_hi`** | single_feature_nan | $0.1094$ | $0.6947$ | $-0.09572$ | 1,993 | $19.0\%$ |
| **`ap_lo`** | single_feature_nan | $0.0009$ | $0.1395$ | $+0.00003$ | 7 | $0.1\%$ |
| **`cholesterol`** | single_feature_nan | $0.0254$ | $0.5834$ | $-0.02523$ | 472 | $4.5\%$ |
| **`gluc`** | single_feature_nan | $0.0053$ | $0.2103$ | $+0.00420$ | 56 | $0.5\%$ |
| **`smoke`** | single_feature_nan | $0.0022$ | $0.1904$ | $+0.00219$ | 42 | $0.4\%$ |
| **`alco`** | single_feature_nan | $0.0017$ | $0.1361$ | $+0.00159$ | 30 | $0.3\%$ |
| **`active`** | single_feature_nan | $0.0062$ | $0.1428$ | $-0.00604$ | 143 | $1.4\%$ |
| **`bmi`** | single_feature_nan | $0.0155$ | $0.2387$ | $-0.00264$ | 274 | $2.6\%$ |
| **`pulse_pressure`** | single_feature_nan | $0.0034$ | $0.0804$ | $+0.00035$ | 100 | $1.0\%$ |
| **`map`** | single_feature_nan | $0.0253$ | $0.2809$ | $+0.00011$ | 270 | $2.6\%$ |
| **`blood_pressure_group`** | grouped_feature_nan | $0.1308$ | $0.7829$ | $-0.09331$ | 2,271 | $21.6\%$ |
| **`anthropometric_group`** | grouped_feature_nan | $0.0253$ | $0.2967$ | $+0.00041$ | 356 | $3.4\%$ |
| **`lifestyle_group`** | grouped_feature_nan | $0.0094$ | $0.1988$ | $-0.00212$ | 203 | $1.9\%$ |
| **`lab_group`** | grouped_feature_nan | $0.0264$ | $0.5834$ | $-0.02435$ | 473 | $4.5\%$ |

---

## 7. Measurement Perturbation Results

Controlled sensitivity experiments simulating empirical shifts, percentile boundary evaluations, and stress tests:

| Experiment Description | Feature / Group | Perturbation Type | Mean Absolute $\Delta p$ | Max Absolute $\Delta p$ | Prediction Flip Rate (%) | Flips (0 $\to$ 1) | Flips (1 $\to$ 0) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **ap_hi = 90 mmHg (1st percentile, derived recomputed)** | `ap_hi` | percentile_replacement | $0.2103$ | $0.8209$ | **$33.7\%$** | 0 | 3,535 |
| **ap_hi = 110 mmHg (5th percentile, derived recomputed)** | `ap_hi` | percentile_replacement | $0.1608$ | $0.8050$ | **$28.5\%$** | 8 | 2,982 |
| **ap_hi = 160 mmHg (95th percentile, derived recomputed)** | `ap_hi` | percentile_replacement | $0.3486$ | $0.8243$ | **$54.1\%$** | 5,679 | 0 |
| **ap_hi = 180 mmHg (99th percentile, derived recomputed)** | `ap_hi` | percentile_replacement | $0.3462$ | $0.8160$ | **$54.2\%$** | 5,688 | 0 |
| **age = 40.0 years (5th percentile)** | `age` | percentile_replacement | $0.1338$ | $0.5984$ | **$12.5\%$** | 2 | 1,314 |
| **age = 64.0 years (95th percentile)** | `age` | percentile_replacement | $0.1546$ | $0.5735$ | **$40.0\%$** | 4,202 | 1 |
| **weight = 55.0 kg (5th percentile, derived recomputed)** | `weight` | percentile_replacement | $0.0493$ | $0.3831$ | **$6.0\%$** | 37 | 594 |
| **weight = 100.0 kg (95th percentile, derived recomputed)** | `weight` | percentile_replacement | $0.0618$ | $0.4014$ | **$12.0\%$** | 1,238 | 18 |
| **SBP +10 mmHg (Shift Up, derived recomputed)** | `ap_hi` | additive_shift | $0.1011$ | $0.5632$ | **$14.5\%$** | 1,520 | 0 |
| **SBP -10 mmHg (Shift Down, derived recomputed)** | `ap_hi` | additive_shift | $0.0807$ | $0.5108$ | **$11.2\%$** | 0 | 1,172 |
| **Age +5.0 Years (Shift Up)** | `age` | additive_shift | $0.0592$ | $0.3337$ | **$12.1\%$** | 1,250 | 17 |
| **Age -5.0 Years (Shift Down)** | `age` | additive_shift | $0.0519$ | $0.2777$ | **$7.4\%$** | 42 | 739 |
| **Weight +10.0 kg (Shift Up, derived recomputed)** | `weight` | additive_shift | $0.0250$ | $0.2742$ | **$3.6\%$** | 374 | 8 |
| **Weight -10.0 kg (Shift Down, derived recomputed)** | `weight` | additive_shift | $0.0325$ | $0.2867$ | **$3.9\%$** | 11 | 400 |
| **Cholesterol forced to 1 (Normal)** | `cholesterol` | categorical_override | $0.0254$ | $0.5834$ | **$4.5\%$** | 1 | 471 |
| **Cholesterol forced to 3 (Well Above)** | `cholesterol` | categorical_override | $0.2188$ | $0.5717$ | **$45.1\%$** | 4,739 | 0 |
| **Glucose forced to 1 (Normal)** | `gluc` | categorical_override | $0.0053$ | $0.2103$ | **$0.5\%$** | 52 | 4 |
| **Glucose forced to 3 (Well Above)** | `gluc` | categorical_override | $0.0205$ | $0.2209$ | **$1.1\%$** | 15 | 97 |
| **Invert Activity Status (0 <-> 1)** | `active` | binary_toggle | $0.0300$ | $0.1442$ | **$6.2\%$** | 513 | 143 |
| **Invert Smoking Status (0 <-> 1)** | `smoke` | binary_toggle | $0.0279$ | $0.2061$ | **$4.7\%$** | 42 | 447 |
| **Invert Alcohol Status (0 <-> 1)** | `alco` | binary_toggle | $0.0304$ | $0.1361$ | **$4.6\%$** | 37 | 445 |
| **Inverted Blood Pressure (SBP <-> DBP, derived recomputed)** | `blood_pressure_inversion` | stress_test_inverted_bp_recomputed | $0.1330$ | $0.7427$ | **$23.6\%$** | 109 | 2,366 |
| **Inverted BP via clean_measurements() [Invalidated to NaN]** | `blood_pressure_preprocessing_path` | stress_test_clean_measurements_path | $0.1308$ | $0.7829$ | **$21.6\%$** | 174 | 2,097 |
| **Extreme SBP Input (ap_hi = 300 mmHg, derived recomputed)** | `ap_hi` | stress_test_extreme_value | $0.3468$ | $0.8118$ | **$54.2\%$** | 5,688 | 0 |

### Methodological Principles of Synthetic Perturbations:
- **Mathematical Coupling**: When `ap_hi` was perturbed, `pulse_pressure` and `map` were recomputed. When `weight` was perturbed, `bmi` was recomputed.
- **Inverted Blood Pressure**:
  - Direct swap with recomputed derived features produced strictly negative pulse pressures (min $-130\text{ mmHg}$, max $-5\text{ mmHg}$), shifting predicted probabilities by mean $|\Delta p| = 0.1330$ (2,475 flips, $23.57\%$) due to tree split evaluations on negative features.
  - In contrast, the actual application preprocessing path (`clean_measurements()`) flags `ap_hi <= ap_lo` as invalid, converts both to NaN, and the pipeline imputer replaces all 4 BP features with valid training medians ($120/80\text{ mmHg}$), shifting probabilities by mean $|\Delta p| = 0.1308$ (2,271 flips, $21.63\%$).
- **Non-Causal Interpretation**: These synthetic feature perturbations are mathematical sensitivity tests, **NOT** clinical or causal interventions. They do not simulate therapeutic interventions or biological pathways.

---

## 8. Validation Error Analysis

Generated figure: [BATCH3C_ERROR_ANALYSIS.png](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3C_ERROR_ANALYSIS.png)

At the primary decision threshold of $0.50$, the validation partition ($N = 10,500$) yields the following breakdown:

```
                              True Dataset Label
                     Actual Class 1         Actual Class 0
                  ┌──────────────────────┬──────────────────────┐
Model     Class 1 │ True Positive (TP)   │ False Positive (FP)  │
Pred      (>=0.50)│ 3,610 (34.4%)        │ 1,201 (11.4%)        │
                  ├──────────────────────┼──────────────────────┤
          Class 0 │ False Negative (FN)  │ True Negative (TN)   │
          (< 0.50)│ 1,637 (15.6%)        │ 4,052 (38.6%)        │
                  └──────────────────────┴──────────────────────┘
```

- **Overall Accuracy**: $72.97\%$ (7,662 / 10,500)
- **Overall Error Rate**: $27.03\%$ (2,838 / 10,500)
- **Error Composition**:
  - **False Negatives**: 1,637 records ($57.68\%$ of all errors)
  - **False Positives**: 1,201 records ($42.32\%$ of all errors)
- **Class-Conditional Error Rates**:
  - **False Positive Rate among Actual 0s**: $22.86\%$ (1,201 / 5,253; Fall-out)
  - **False Negative Rate among Actual 1s**: $31.20\%$ (1,637 / 5,247; Miss Rate)

### Feature Profile Divergence Between Outcomes:

| Feature | True Negative (TN) Mean ± Std | False Positive (FP) Mean ± Std | False Negative (FN) Mean ± Std | True Positive (TP) Mean ± Std | Analytical Explanation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`ap_hi`** (mmHg) | $115.5 \pm 8.5$ | **$133.7 \pm 13.9$** | **$118.3 \pm 7.0$** | $140.8 \pm 15.8$ | FPs have markedly elevated SBP (+18.2 mmHg vs TN); FNs have optimal SBP (-22.5 mmHg vs TP). |
| **`age`** (years) | $50.2 \pm 6.3$ | **$56.9 \pm 5.9$** | **$52.4 \pm 5.9$** | $55.9 \pm 6.4$ | FPs are significantly older (+6.7 years vs TN); FNs are younger (-3.5 years vs TP). |
| **`weight`** (kg) | $69.6 \pm 12.0$ | **$77.7 \pm 15.0$** | **$72.4 \pm 12.9$** | $78.6 \pm 15.4$ | Higher body mass elevates model output, contributing to FP classification. |
| **`cholesterol`** (level) | $1.1 \pm 0.3$ | **$1.6 \pm 0.8$** | **$1.1 \pm 0.4$** | $1.7 \pm 0.8$ | Elevated cholesterol is present in FPs and absent in FNs. |

### Core Root Cause of Classification Discordance:
Model predictions track the primary learned covariates (`ap_hi`, `age`, `cholesterol`). When an uninfected dataset record presents with stage 1 hypertension and older age, the tree ensemble outputs $p \ge 0.50$ (False Positive). Conversely, when a positive record has optimal blood pressure ($118\text{ mmHg}$) and younger age ($52\text{ years}$), the model outputs $p < 0.50$ (False Negative). This reflects the inherent limitation of predicting cardiovascular status from routine non-invasive screening covariates alone.

---

## 9. Dataset Limitations & Generalization Assessment

> [!WARNING]
> **External Generalization Warning**:
> This model has **NOT** been externally validated. It must **NOT** be used as a medical diagnostic device or clinical decision tool.

1. **Single-Dataset Observational Evaluation**:
   The evaluation is conducted strictly within a single observational dataset from Kaggle ($N = 70,000$). It lacks multi-center clinical validation, prospective longitudinal follow-up, time-to-event tracking, or adjudicated hospital endpoint records.
2. **Potential Selection & Referral Bias**:
   The data originates from an unknown clinical screening cohort. Referral filters, hospitalization status, and regional clinical threshold differences are undocumented.
3. **Self-Reported Lifestyle Variables**:
   Smoking, alcohol consumption, and physical activity are binary self-reported flags ($0/1$). They lack pack-year quantification, frequency, duration, or objective biochemical verification (e.g., cotinine testing).
4. **Lack of Geographic and Ethnic Diversity (No Indian Cohort Evidence)**:
   The dataset reflects an unspecified European screening population. Risk dynamics (e.g., premature coronary artery disease risk at lower BMI in South Asian populations) differ significantly. There is **zero empirical evidence** that this model generalizes to Indian or other non-European populations.
5. **Shared-Split Subgroup Boundaries**:
   All subgroups analyzed in Batch 3C originate from the same single observational split. True external validation requires testing on an independently collected, geographically distinct cohort.

---

## 10. Statistical Uncertainty & Methodological Guardrails

- **Bootstrap Protocol**: $B = 1,000$ iterations with replacement; percentile-based 95% confidence intervals.
- **Direct Differences**: Between-group differences are evaluated via direct joint bootstrap resampling, avoiding misleading claims based on overlapping marginal CIs.
- **No Inferred Fairness Claims**: Variations in subgroup metrics stem from joint thresholding, age distribution shifts, and learned tree splits. They do **not** imply algorithmic fairness or clinical equivalence.
- **Strict Test Set Isolation**: Test row indices may exist in split metadata, but test records were strictly excluded from feature engineering, model evaluation, and robustness analysis; their feature and target data were not materialized by the train-validation loader.

---

## 11. Audit Status & Summary of Artifacts

This technical report represents the formal **Batch 3C Statistical and Robustness Audit**.

### Key Deliverables:
- Source modules: `src/subgroup_analysis.py`, `src/error_analysis.py`, `src/robustness.py`
- Test suites: `tests/test_subgroup_analysis.py`, `tests/test_robustness.py`
- Visualizations: `reports/BATCH3C_SUBGROUP_PERFORMANCE.png`, `reports/BATCH3C_SENSITIVITY_HEATMAP.png`, `reports/BATCH3C_ERROR_ANALYSIS.png`
- Structured datasets: `reports/BATCH3C_SUBGROUP_METRICS.csv`, `reports/BATCH3C_SENSITIVITY_SUMMARY.csv`, `reports/BATCH3C_ROBUSTNESS_METRICS.json`
- Report: `reports/BATCH3C_ROBUSTNESS_REPORT.md`
