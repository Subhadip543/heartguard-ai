# Model Card — HeartGuard AI (HistGradientBoosting Candidate)

Based on the Model Card framework proposed by Mitchell et al. (2019).

---

## 1. Model Details

- **Model Name**: HeartGuard AI — 70k CVD Classifier (HistGradientBoosting)
- **Model Version**: 2.0-candidate (Batch 2)
- **Architecture**: `sklearn.ensemble.HistGradientBoostingClassifier` within an end-to-end `sklearn.pipeline.Pipeline`
- **File Artifact**: `models/hist_gradient_boosting.joblib`
- **File Size**: $397\text{ KB}$ ($0.39\text{ MB}$)
- **Hyperparameters**:
  - `learning_rate`: $0.05$
  - `max_iter`: $120$
  - `max_depth`: $5$
  - `min_samples_leaf`: $40$
  - `l2_regularization`: $2.0$
  - `random_state`: $42$
- **Developers**: HeartGuard AI Project Team
- **Date**: November 2026

---

## 2. Intended Purpose

- **Intended Use**: Academic and educational research benchmarking for cardiovascular risk prediction using tabular demographic and physiological data.
- **Primary Goal**: Explore trade-offs between linear, bagged, and boosted architectures, analyzing clinical sensitivity across decision thresholds.
- **Prohibited Use**:
  - **Clinical Diagnosis**: This model is strictly prohibited from being used as a diagnostic tool or standalone medical device.
  - **Treatment Decisions**: Must not be used to initiate, alter, or withhold medical treatment, prescriptions, or clinical interventions.
  - **Emergency Care**: Unsuitable for acute clinical workflows or emergency triage.

---

## 3. Training & Evaluation Data

- **Source Dataset**: Kaggle Cardiovascular Disease Dataset by Svetlana Ulianova (sulianova).
- **Cohort Composition**: 70,000 adult patient examination records.
- **Target Variable (`cardio`)**: Binary indicator of cardiovascular disease presence (`0` = absence, `1` = presence). Naturally balanced: $35,021$ class 0 ($50.03\%$), $34,979$ class 1 ($49.97\%$).
- **Partitioning**:
  - Training ($70\%$): $49,000$ records (fit for preprocessors and model weights).
  - Validation ($15\%$): $10,500$ records (used for tuning and threshold analysis).
  - Test ($15\%$): $10,500$ records (strictly held out, untouched).

---

## 4. Input Features (14 Predictive Features)

1. `age`: Patient age in years (float)
2. `gender`: Patient sex (categorical: 1=female, 2=male; one-hot encoded)
3. `height`: Height in cm (float, median imputed)
4. `weight`: Weight in kg (float, median imputed)
5. `ap_hi`: Systolic blood pressure in mmHg (float, median imputed)
6. `ap_lo`: Diastolic blood pressure in mmHg (float, median imputed)
7. `cholesterol`: Serum cholesterol level (ordinal: 1=normal, 2=above normal, 3=well above normal)
8. `gluc`: Blood glucose level (ordinal: 1=normal, 2=above normal, 3=well above normal)
9. `smoke`: Tobacco smoking habit (binary: 0=no, 1=yes)
10. `alco`: Alcohol intake (binary: 0=no, 1=yes)
11. `active`: Physical activity status (binary: 0=no, 1=yes)
12. `bmi`: Body Mass Index ($\text{kg} / \text{m}^2$) (derived float)
13. `pulse_pressure`: $\text{ap\_hi} - \text{ap\_lo}$ in mmHg (derived float)
14. `map`: Mean arterial pressure in mmHg (derived float)

---

## 5. Performance Metrics (Validation Set, $N = 10,500$)

- **ROC-AUC**: **0.7972**
- **Accuracy**: **72.97%**
- **Balanced Accuracy**: **72.97%**
- **Precision**: **75.04%** (at default 0.50 threshold)
- **Recall (Sensitivity)**: **68.80%** (at default 0.50 threshold)
- **F1-Score**: **0.7178** (at default 0.50 threshold)
- **Confusion Matrix Breakdown (at 0.50 threshold)**:
  - True Negatives (TN): $4,052$
  - False Positives (FP): $1,201$
  - False Negatives (FN): $1,637$
  - True Positives (TP): $3,610$

---

## 6. Known Limitations

1. **Lack of Demonstrated Calibration**: While the model ranks risk well (ROC-AUC 0.7972), its raw predicted probabilities have not undergone formal calibration curve analysis or Platt/isotonic scaling.
2. **Cross-Sectional Limitation**: Data represents a single snapshot per patient; it does not account for temporal blood pressure variability or longitudinal trends.
3. **Absence of Diagnostic Biomarkers**: Omits high-fidelity clinical biomarkers such as troponins, LDL/HDL fractions, HbA1c, family history, and electrocardiograms (ECGs).
4. **Self-Reporting Bias**: Behavioral variables (`smoke`, `alco`, `active`) rely on self-reported patient claims, which frequently exhibit social desirability bias.

---

## 7. Potential Sources of Bias

- **Geographic / Demographic Bias**: The underlying dataset originates from an Eastern European population. Risk factor weights (e.g., alcohol consumption or dietary salt intake) may not generalize to other demographic cohorts without local recalibration.
- **Class Balance vs. Clinical Prevalence**: The dataset has an artificial 50/50 balance. In general screening populations, true CVD prevalence is typically lower (e.g., 5–15%). Deploying without prior-probability adjustment would lead to higher real-world false alarm rates.

---

## 8. Why This Model is Not a Medical Diagnostic System

1. **No Clinical Trial Validation**: Has not undergone prospective clinical evaluation or peer-reviewed clinical validation.
2. **No Regulatory Clearance**: Not evaluated, registered, or approved by the US FDA, European EMA, or equivalent medical device authorities.
3. **Inherent Statistical Uncertainty**: At the default threshold, the model misses $31.2\%$ of positive cases ($1,637$ false negatives in validation data). In medicine, unassisted decisions based on such error rates present severe patient safety risks.
