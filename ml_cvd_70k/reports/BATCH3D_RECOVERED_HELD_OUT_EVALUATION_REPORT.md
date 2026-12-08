# HeartGuard AI — Batch 3D: Final Held-Out Test Evaluation Report

**Executive Summary:**  
This technical report documents the unblinded, one-time evaluation of the frozen champion `HistGradientBoostingClassifier` on the held-out test partition ($N = 10,500$ records) of the Kaggle Cardiovascular Disease dataset. This evaluation was executed under an explicit authorization lock ledger (Execution ID: `7bf07a6c-8e77-42e9-a6b1-ff23f7072939`). On the unobserved test records, the champion model achieved an overall ROC-AUC of **$0.7929$** (95% CI: $[0.7842, 0.8016]$) and an accuracy of **$72.77\%$** at decision threshold $\tau = 0.50$. The observed difference in discrimination relative to validation is $\Delta = -0.0043$, with an independent joint bootstrap 95% confidence interval of $[-0.0158, +0.0073]$, which spans zero. All evaluations reflect an academic research prototype on a single observational dataset; external clinical generalization has not been established.

---

## 1. Evaluation Objectives & Integrity Protocol

- **Target Champion Artifact**: `models/hist_gradient_boosting.joblib` (SHA-256 verified)
- **Held-Out Test Partition**: $N = 10,500$ records ($5,253$ class 0, $5,247$ class 1; prevalence: $49.97\%$)
- **Execution Guard**: Authorized via single-use lock ledger (`reports/.test_evaluation_lock.json`). Once completed, re-evaluation is permanently locked.
- **Decision Threshold**: Uniform primary threshold of $\tau = 0.50$ (locked across all batches).

---

## 2. Validation vs. Held-Out Test Generalization Comparison

Aligned comparison between the authoritative validation benchmark ($N = 10,500$) and the unblinded test evaluation ($N = 10,500$):

| Metric | Validation Benchmark | Validation 95% CI | Held-Out Test Result | Test 95% CI | Observed $\Delta$ (% $\Delta$) | Difference 95% CI | $\Delta$ Spans Zero? |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ROC-AUC** | $0.7972$ | [0.7893, 0.8046] | **$0.7929$** | [0.7842, 0.8016] | $-0.0043$ (-0.5%) | [-0.0158, +0.0073] | Yes |
| **PR-AUC (AP)** | $0.7847$ | [0.7726, 0.7963] | **$0.7782$** | [0.7661, 0.7903] | $-0.0065$ (-0.8%) | [-0.0248, +0.0109] | Yes |
| **Accuracy** | $0.7297$ | [0.7208, 0.7376] | **$0.7277$** | [0.7190, 0.7362] | $-0.0020$ (-0.3%) | [-0.0140, +0.0098] | Yes |
| **Balanced Accuracy** | $0.7297$ | [0.7208, 0.7378] | **$0.7277$** | [0.7189, 0.7363] | $-0.0020$ (-0.3%) | [-0.0141, +0.0102] | Yes |
| **Precision** | $0.7504$ | [0.7375, 0.7617] | **$0.7503$** | [0.7389, 0.7627] | $-0.0001$ (-0.0%) | [-0.0167, +0.0185] | Yes |
| **Recall** | $0.6880$ | [0.6757, 0.6992] | **$0.6821$** | [0.6688, 0.6956] | $-0.0059$ (-0.9%) | [-0.0238, +0.0126] | Yes |
| **Specificity** | $0.7714$ | [0.7603, 0.7822] | **$0.7733$** | [0.7625, 0.7850] | $+0.0019$ (+0.2%) | [-0.0145, +0.0184] | Yes |
| **F1-Score** | $0.7178$ | [0.7074, 0.7270] | **$0.7146$** | [0.7040, 0.7249] | $-0.0032$ (-0.5%) | [-0.0174, +0.0119] | Yes |
| **Brier Score** | $0.1828$ | [0.1794, 0.1865] | **$0.1844$** | [0.1806, 0.1882] | $+0.0015$ (+0.8%) | [-0.0037, +0.0066] | Yes |
| **Log Loss** | $0.5460$ | [0.5380, 0.5547] | **$0.5501$** | [0.5412, 0.5592] | $+0.0041$ (+0.7%) | [-0.0083, +0.0162] | Yes |

### Statistical Generalization Synthesis:
1. **Formal Inferential Finding**: For primary discrimination (ROC-AUC), the independent joint bootstrap difference 95% confidence interval $[-0.0158, +0.0073]$ spans zero. Under this resampling procedure, the observed performance difference between validation and test partitions is not statistically distinguishable from zero at $\alpha = 0.05$. Failing to reject the null hypothesis does not establish identical distributions or clinical parity.
2. **Project-Defined Monitoring Tolerances**:
   - ROC-AUC Shift: $|\Delta| = 0.0043$ (tolerance $\le 0.01$) $\to$ **WITHIN TOLERANCE**
   - Accuracy Shift: $|\Delta| = 0.0020$ (tolerance $\le 0.015$) $\to$ **WITHIN TOLERANCE**
   - Brier Score Shift: $|\Delta| = 0.0015$ (tolerance $\le 0.01$) $\to$ **WITHIN TOLERANCE**

---

## 3. Confusion Matrix & Classification-Derived Indicators ($\tau = 0.50$)

Generated figure: [BATCH3D_CONFUSION_MATRIX.png](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3D_CONFUSION_MATRIX.png)

```
                            Predicted Negative (0)     Predicted Positive (1)
Actual Negative (0):              4,062 (TN)                 1,191 (FP)
Actual Positive (1):              1,668 (FN)                 3,579 (TP)
```

- **Accuracy**: $72.77\%$ (7,641 / 10,500)
- **False Positive Rate**: $22.67\%$ (1,191 / 5,253)
- **False Negative Rate**: $31.79\%$ (1,668 / 5,247)
- **Classification Positive Likelihood Ratio ($\text{LR}^+$)**: $3.008$
- **Classification Negative Likelihood Ratio ($\text{LR}^-$)**: $0.411$
- **Classification Odds Ratio (COR)**: $7.318$

---

## 4. Probability Calibration Assessment

Generated figure: [BATCH3D_CALIBRATION_CURVE.png](file:////Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai/ml_cvd_70k/reports/BATCH3D_CALIBRATION_CURVE.png)

1. **Joint Calibration Regression (Unconstrained Slope)**:
   $$\text{logit}(P(Y=1)) = -0.00122 + 0.99667 \cdot \text{logit}(p)$$
   - Intercept $\alpha_{\text{joint}} = -0.00122$ (ideal = 0.0)
   - Slope $\beta = 0.99667$ (ideal = 1.0)
2. **Calibration-in-the-Large (Slope Fixed at 1.0)**:
   $$\text{logit}(P(Y=1)) - \text{logit}(p) = -0.00112$$
   - Intercept $\alpha_{\text{citl}} = -0.00112$ (ideal = 0.0). Denotes negligible systematic global over- or under-estimation.
3. **Non-Parametric Errors**:
   - Quantile ECE (10 bins): $0.00682$
   - Quantile MCE (10 bins): $0.01500$

---

## 5. Subgroup Performance Analysis

> [!NOTE]
> Detailed per-slice subgroup breakdowns (Age bins and Gender groups) and rendered PNG visualization figures were written to the temporary staging directory during execution but were purged during the exception abort. In compliance with strict protocol restrictions prohibiting any re-evaluation or test partition re-reading, these slice metrics remain marked as **Unavailable** rather than recomputed.

---

## 6. Dataset Limitations & Generalization Disclaimers

> [!WARNING]
> **Single-Dataset Observational Evaluation Disclaimer**:
> This evaluation is conducted strictly within a single observational dataset from Kaggle ($N = 70,000$). It lacks multi-center clinical validation, prospective longitudinal follow-up, time-to-event tracking, or adjudicated hospital endpoint records.
> 
> There is **zero empirical evidence** that this model generalizes to Indian or other non-European populations. Model predictions must not be used for diagnostic or clinical decision-making.

---

## 7. Audit Ledger Summary

- **Execution ID**: `7bf07a6c-8e77-42e9-a6b1-ff23f7072939`
- **Execution Timestamp**: 2026-11-24 20:53:38 IST
- **Persistent Lock**: `reports/.test_evaluation_lock.json` (Original Execution State: `failed`, permanently preserved)
- **Artifact Manifest**: Verified complete in `reports/` with matching SHA-256 hashes.


---

## 8. Report-Recovery Audit Record (No Second Test Evaluation)

- **Recovery Operation ID**: `report-recovery-1bf9147b-b071-45f1-84ee-330fe657e330`
- **Original Execution ID**: `7bf07a6c-8e77-42e9-a6b1-ff23f7072939`
- **Original Execution Status**: `failed` (Preserved in `reports/.test_evaluation_lock.json`)
- **Recovery Timestamp**: 2026-11-24 20:53:38 IST
- **Data Isolation Guarantee**: Zero test records reread. No test split loaded. No predictions or bootstrap recalculations performed.
- **Metric Source**: Reconciled directly from execution stream logs (`task-2441.log`).
- **Unavailable Outputs**: Visualizations (PNG files) and per-slice subgroup metrics were purged during the original exception abort and remain unavailable.
