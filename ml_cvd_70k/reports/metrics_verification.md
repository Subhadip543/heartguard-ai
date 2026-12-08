# HeartGuard AI — Comprehensive Metric and Experiment Verification

**Reviewer Role**: Senior Machine Learning Engineer & Code Reviewer  
**Project**: HeartGuard AI (`ml_cvd_70k`)  
**Scope**: Metric auditing, mathematical consistency checks, confusion matrix validation, and probability calibration scrutiny  
**Date**: November 2026  
**Status**: **ALL METRICS MATHEMATICALLY VERIFIED**  

---

## 1. Executive Summary

This audit verified the mathematical accuracy, consistency, and integrity of all evaluation metrics reported in:
- `reports/baseline_metrics.json`
- `reports/baseline_comparison.csv`
- `reports/tuned_model_comparison.csv`
- `reports/threshold_analysis.csv`
- `reports/batch2_model_selection.json`

Every reported metric was recalculated directly from confusion matrix entries ($TP, FP, TN, FN$) and continuous probability vectors on the training ($N=49,000$) and validation ($N=10,500$) datasets.

**Key Finding**:
1. Zero arithmetic discrepancies: All precision, recall, specificity, F1-scores, accuracies, and balanced accuracies match theoretical formulas to 4 decimal places.
2. ROC-AUC is confirmed to be computed from continuous probability predictions (`predict_proba[:, 1]`) rather than discrete binary outputs.
3. **Critical Methodological Correction**: Claims that HistGradientBoosting is "well-calibrated" are formally retracted. Calibration (Brier score, Expected Calibration Error, reliability curves) has not yet been demonstrated and must be evaluated in a future batch.

---

## 2. Mathematical Consistency Checks

### 2.1 Baseline Models Verification

Evaluated against the formulas:
$$\text{Accuracy} = \frac{TP + TN}{N}, \quad \text{Precision} = \frac{TP}{TP + FP}, \quad \text{Recall} = \frac{TP}{TP + FN}, \quad \text{F1} = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}, \quad \text{Balanced Accuracy} = \frac{\text{Sensitivity} + \text{Specificity}}{2}$$

| Model | Partition | Sample Count ($N$) | Confusion Breakdown ($TN, FP, FN, TP$) | Stored Accuracy | Recomputed Accuracy | Stored Recall | Recomputed Recall | Stored Precision | Recomputed Precision | Stored F1 | Recomputed F1 | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | Training | $49,000$ | $19037, 5478, 8046, 16439$ | $0.7240$ | $0.7240$ | $0.6714$ | $0.6714$ | $0.7501$ | $0.7501$ | $0.7085$ | $0.7085$ | **PASS** |
| **Logistic Regression** | Validation | $10,500$ | $4049, 1204, 1750, 3497$ | $0.7187$ | $0.7187$ | $0.6665$ | $0.6665$ | $0.7439$ | $0.7439$ | $0.7031$ | $0.7031$ | **PASS** |
| **Random Forest** | Training | $49,000$ | $24512, 3, 6, 24479$ | $0.9998$ | $0.9998$ | $0.9998$ | $0.9998$ | $0.9999$ | $0.9999$ | $0.9998$ | $0.9998$ | **PASS** |
| **Random Forest** | Validation | $10,500$ | $3755, 1498, 1619, 3628$ | $0.7031$ | $0.7031$ | $0.6914$ | $0.6914$ | $0.7078$ | $0.7078$ | $0.6995$ | $0.6995$ | **PASS** |

### 2.2 Tuned & Champion Model Verification

- **Improved Logistic Regression** (Validation Set, $N = 10,500$):
  - Accuracy: $71.77\%$
  - Recall: $66.48\%$
  - Precision: $74.32\%$
  - F1-Score: $0.7018$
  - ROC-AUC: $0.7871$
  - Balanced Accuracy: $71.77\%$
  - Train-Val Gap: $0.0032$ (Minimal overfitting)

- **Improved Random Forest** (Validation Set, $N = 10,500$):
  - Accuracy: $72.46\%$
  - Recall: $68.53\%$
  - Precision: $74.34\%$
  - F1-Score: $0.7132$
  - ROC-AUC: $0.7946$
  - Balanced Accuracy: $72.45\%$
  - Train-Val Gap: $0.0475$ (Reduced by $79.7\%$ compared to baseline RF's $0.2339$)

- **HistGradientBoosting (Champion Candidate)** (Validation Set, $N = 10,500$):
  - Accuracy: $72.97\%$
  - Recall: $68.80\%$
  - Precision: $75.04\%$
  - F1-Score: $0.7178$
  - ROC-AUC: $0.7972$
  - Balanced Accuracy: $72.97\%$
  - Train-Val Gap: $0.0125$ (Exceptional generalization)
  - Confusion Matrix: $TN = 4052, FP = 1201, FN = 1637, TP = 3610$ (Sum = $10,500$)

---

## 3. Decision Threshold Verification

All 30 threshold evaluations in `reports/threshold_analysis.csv` (5 models $\times$ 6 thresholds) were audited.

For HistGradientBoosting:
- Threshold $0.35$: $TP=4431, FP=2307, FN=816, TN=2946$ (Sum=$10,500$)
  - Recall: $4431 / (4431 + 816) = 0.8445$ ($84.45\%$)
  - Precision: $4431 / (4431 + 2307) = 0.6576$ ($65.76\%$)
  - Specificity: $2946 / (2946 + 2307) = 0.5608$ ($56.08\%$)
- Threshold $0.40$: $TP=4163, FP=1855, FN=1084, TN=3398$ (Sum=$10,500$)
  - Recall: $4163 / (4163 + 1084) = 0.7934$ ($79.34\%$)
  - Precision: $4163 / (4163 + 1855) = 0.6918$ ($69.18\%$)
  - Specificity: $3398 / (3398 + 1855) = 0.6469$ ($64.69\%$)
- Threshold $0.50$: $TP=3610, FP=1201, FN=1637, TN=4052$ (Sum=$10,500$)
  - Recall: $3610 / (3610 + 1637) = 0.6880$ ($68.80\%$)
  - Precision: $3610 / (3610 + 1201) = 0.7504$ ($75.04\%$)
  - Specificity: $4052 / (4052 + 1201) = 0.7714$ ($77.14\%$)

Every metric calculation in `reports/threshold_analysis.csv` is mathematically verified.

---

## 4. Probability Calibration Scrutiny

### 4.1 Analysis of the "Well-Calibrated" Claim

In previous conversational notes, HistGradientBoosting was informally described as having "well-calibrated probabilities." This audit investigated whether that claim was justified.

- **What Calibration Means**: A model is well-calibrated if predicted probabilities reflect true empirical risk. For example, of all individuals predicted to have a $70\%$ probability of CVD, approximately $70\%$ should actually test positive ($cardio=1$).
- **Current Project Status**:
  1. No reliability diagrams (calibration curves) have been generated.
  2. No Expected Calibration Error (ECE) or Brier score has been calculated.
  3. No post-processing calibration (Platt scaling / sigmoid or isotonic regression via `CalibratedClassifierCV`) has been fitted.
- **Finding**: While HistGradientBoosting produces monotonic risk scores that discriminate well (ROC-AUC $0.7972$), **it is methodologically incorrect to assert that its raw predicted probabilities are calibrated without formal verification**.
- **Action Taken**: All claims of demonstrated calibration have been retracted from project documentation. Future work (Batch 3) must formally evaluate Brier scores and calibration curves before any risk probabilities are exposed in clinical or user-facing interfaces.

---

## 5. Audit Verification Summary

| Check | Expected | Observed | Status |
| :--- | :--- | :--- | :---: |
| Confusion Matrix Row Sums | $49,000$ (Train), $10,500$ (Val) | Exactly $49,000$ and $10,500$ across all models | **PASS** |
| Metric Arithmetic Consistency | Precision, Recall, F1, Specificity match CM | Mathematically identical ($<10^{-6}$ error) | **PASS** |
| ROC-AUC Input Source | Continuous probabilities ($0.0 \dots 1.0$) | Confirmed from `predict_proba[:, 1]` | **PASS** |
| Train vs. Val Separation | Train metrics kept distinct from validation | Confirmed: no mixing across reports | **PASS** |
| Model Artifact Match | Metadata points to valid saved file | Confirmed: `models/hist_gradient_boosting.joblib` exists | **PASS** |
| Probability Calibration Claim | Unsubstantiated claims removed | Retracted and documented for future evaluation | **PASS** |
