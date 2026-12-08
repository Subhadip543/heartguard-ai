# HeartGuard AI — Batch 3B: Model Explainability & Interpretation Report

**Executive Summary:**  
This technical report documents the implementation, validation, and empirical findings of the **Model Explainability & Interpretation (Batch 3B)** framework for the champion `HistGradientBoostingClassifier` on the Kaggle Cardiovascular Disease dataset ($N = 70,000$). The objective of this phase is transparency and interpretability—understanding what driving factors guide global and individual model predictions—without retraining, tuning, or altering the champion model artifact. All analyses adhere strictly to audit corrections: Partial Dependence is restricted to continuous `age` and discrete categorical `cholesterol` with explicit documentation of correlation limitations, permutation importance and SHAP are framed strictly as model attribution in log-odds space, positive and negative SHAP contributions are preserved strictly distinct from actual medical risk, and local case studies are described in terms of dataset records and labels rather than clinical diagnostic claims.

---

## 1. Project Context & Objectives

- **Project Directory**: `ml_cvd_70k/`
- **Target Champion Model**: `HistGradientBoostingClassifier` (`models/hist_gradient_boosting.joblib`)
- **Validation Discrimination**: ROC-AUC = $0.79721$, Balanced Accuracy = $72.97\%$
- **Batch 3A Baseline**: Probability calibration assessment confirmed that post-hoc sigmoid and isotonic calibration do not improve Brier score ($0.18283$) or calibration slope ($1.00491$). The original uncalibrated model remains the champion.
- **Explainability Goals**:
  1. Determine global feature contributions across model-agnostic (validation-set permutation) and game-theoretic (SHAP log-odds) perspectives.
  2. Characterize non-linear feature effects and model-output transition regions using empirical dependence and marginal partial dependence.
  3. Explain local prediction decisions deterministically for representative dataset records, distinguishing model predictions from ground-truth dataset labels.
  4. Formulate rigorous methodological boundaries distinguishing positive/negative SHAP contributions in log-odds space from actual medical risk and clinical diagnosis.

---

## 2. Explainability Methodology & Technical Framework

A four-pillar explainability framework was selected and implemented:

```
                          ┌────────────────────────────────────────────────────────┐
                          │   Champion HistGradientBoosting Pipeline (Untouched)   │
                          └────────────────────────────────────────────────────────┘
                                                     │
                 ┌───────────────────────────────────┼───────────────────────────────────┐
                 ▼                                   ▼                                   ▼
   ┌───────────────────────────┐       ┌───────────────────────────┐       ┌───────────────────────────┐
   │ Validation-Set            │       │ SHAP Global & Local       │       │ Partial Dependence        │
   │ Permutation Importance    │       │ TreeExplainer (Log-Odds)  │       │ Analysis (PDP Curves)     │
   ├───────────────────────────┤       ├───────────────────────────┤       ├───────────────────────────┤
   │ • Evaluation: N = 10,500  │       │ • Exact TreeExplainer     │       │ • Marginal model response │
   │ • Scoring: ROC-AUC drop   │       │ • Additivity verified     │       │ • Features: age, chol     │
   │ • Scoring: Brier increase │       │   (|error| < 1e-14)       │       │ • Discrete chol [1, 2, 3] │
   │ • Repeats: 10 shuffles    │       │ • Beeswarm & Dependence   │       │ • Coupled features        │
   │ • Breaks joint covariance │       │ • Log-odds margin space   │       │   excluded; correlation   │
   │   documented              │       │ • Preserves gap to risk   │       │   caveat documented       │
   └───────────────────────────┘       └───────────────────────────┘       └───────────────────────────┘
                                                     │
                                                     ▼
                                       ┌───────────────────────────┐
                                       │ Deterministic Validation  │
                                       │ Case Studies              │
                                       ├───────────────────────────┤
                                       │ • True Positive (p=92.5%) │
                                       │ • True Negative (p=2.3%)  │
                                       │ • False Positive (p=92.8%)│
                                       │ • False Negative (p=3.6%) │
                                       └───────────────────────────┘
```

### 2.1 Validation-Set Permutation Importance
- **Protocol**: Validation-set permutation importance (specifically evaluated on the untouched validation partition, $N = 10,500$, with $10$ independent random shuffles per feature). **This is an out-of-sample validation evaluation, NOT an out-of-fold cross-validation procedure, and NOT an evaluation on the held-out test partition.**
- **Metrics**:
  1. **Mean Decrease in ROC-AUC**: Quantifies discrimination loss when a feature's empirical relationship with the target is destroyed.
  2. **Mean Increase in Brier Score**: Evaluated via `scoring="neg_brier_score"`. A drop in negative Brier score directly represents an increase in squared prediction error (higher value indicates greater deterioration in validation prediction error under permutation). It reflects empirical sensitivity to feature disruption, NOT evidence of post-hoc calibration need.
- **Correlation Caveat**: Independent permutation breaks natural feature correlations. When a feature such as `ap_hi` is permuted independently, the model evaluates synthetic records where `ap_hi` is mismatched with `map` and `ap_lo`. Thus, the resulting importance reflects the model's structural reliance on that feature under this permutation procedure rather than proof of biological dominance.

### 2.2 SHAP (SHapley Additive exPlanations)
- **Engine**: `shap.TreeExplainer` applied to the underlying `HistGradientBoostingClassifier` tree ensemble using preprocessed features `preprocessor.transform(X)`.
- **Attribution Space**: Log-odds margin space ($\text{decision\_function}$). The expected value base rate is $\phi_0 = 0.00857$ log-odds ($\sigma(\phi_0) = 50.21\%$ prior probability).
- **Exact Additivity Verification**:
  $$\text{margin}(x) = \phi_0 + \sum_{j=1}^{14} \phi_j(x), \quad p(x) = \frac{1}{1 + e^{-\text{margin}(x)}}$$
  Empirical verification across all validation records confirmed:
  - $\max |\text{margin}(x) - (\phi_0 + \sum \phi_j)| = 8.44 \times 10^{-15}$
  - $\max |p(x) - \sigma(\text{margin}(x))| = 1.78 \times 10^{-15}$
  - Mathematical reconstruction is exact down to floating-point rounding limits.

### 2.3 Partial Dependence Plots (PDP)
- **Engine**: `sklearn.inspection.PartialDependenceDisplay` computed across $2,000$ training reference samples.
- **Features Evaluated**: Strictly `["age", "cholesterol"]`.
- **Exclusion of Mathematically Coupled Features**: `ap_hi`, `ap_lo`, `map`, `pulse_pressure`, `weight`, and `bmi` are explicitly excluded from PDP analysis because they are mathematically linked:
  $$\text{pulse\_pressure} = \text{ap\_hi} - \text{ap\_lo}, \quad \text{map} = \frac{\text{ap\_hi} + 2 \cdot \text{ap\_lo}}{3}, \quad \text{bmi} = \frac{\text{weight}}{(\text{height} / 100)^2}$$
  Perturbing any one of these features across a synthetic grid while holding the others constant evaluates physiologically and mathematically impossible feature combinations (e.g., SBP of $180\text{ mmHg}$ with MAP of $80\text{ mmHg}$).
- **Categorical Handling**: `cholesterol` is evaluated as a genuine discrete categorical feature strictly over observed categories `[1, 2, 3]`. No fractional cholesterol values are generated or evaluated.
- **Population Correlation Limitation**: Even after excluding mathematically coupled features, `age` and `cholesterol` may still be correlated with other features in the dataset (such as blood pressure). Because Partial Dependence averages predictions across the sample while fixing target features at specified grid points, it can evaluate combinations that are uncommon or rare in the observed population. PDP curves represent marginal model responses holding other features fixed; they are descriptive model analyses, **NOT causal or clinical intervention simulations**.

---

## 3. Global Feature Importance Findings

Results from validation-set permutation importance ($N = 10,500$, $10$ repeats) and global mean absolute SHAP values:

| Rank | Feature | Mean ROC-AUC Decrease ± Std | Mean Brier Score Increase ± Std | Mean \|SHAP\| (Log-Odds) | Primary Interpretation |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | **`ap_hi`** | **$0.14985 \pm 0.00540$** | **$0.06288 \pm 0.00210$** | **$0.74832$** | Primary driver of model prediction sensitivity under independent permutation |
| **2** | **`age`** | **$0.03663 \pm 0.00155$** | **$0.01398 \pm 0.00056$** | **$0.29325$** | Strong monotonically increasing feature contribution across age range |
| **3** | **`cholesterol`** | **$0.03231 \pm 0.00228$** | **$0.01531 \pm 0.00108$** | **$0.21766$** | Categorical step increases for levels 2 (above normal) and 3 (well above) |
| **4** | **`map`** | **$0.00655 \pm 0.00097$** | **$0.00287 \pm 0.00037$** | **$0.13982$** | Derived interaction feature ($\text{ap\_hi} + 2\cdot\text{ap\_lo})/3$ |
| **5** | **`bmi`** | **$0.00364 \pm 0.00050$** | **$0.00153 \pm 0.00022$** | **$0.07954$** | Engineered ratio feature ($\text{weight} / \text{height}^2$) |
| **6** | **`weight`** | $0.00207 \pm 0.00036$ | $0.00076 \pm 0.00014$ | $0.04785$ | Correlated anthropometric input |
| **7** | **`gluc`** | $0.00163 \pm 0.00028$ | $0.00055 \pm 0.00010$ | $0.02827$ | Modest contribution for elevated glucose levels |
| **8** | **`active`** | $0.00120 \pm 0.00049$ | $0.00049 \pm 0.00020$ | $0.04577$ | Negative log-odds attribution (activity flag reduces model score) |
| **9** | **`smoke`** | $0.00108 \pm 0.00016$ | $0.00043 \pm 0.00006$ | $0.02182$ | Minor attribution in presence of BP/age features |
| **10**| **`pulse_pressure`**| $0.00039 \pm 0.00011$ | $0.00012 \pm 0.00004$ | $0.00909$ | Engineered difference feature ($\text{ap\_hi} - \text{ap\_lo}$) |
| **11**| **`alco`** | $0.00035 \pm 0.00018$ | $0.00016 \pm 0.00007$ | $0.01659$ | Minor attribution from self-reported behavioral input |
| **12**| **`height`** | $0.00034 \pm 0.00028$ | $0.00010 \pm 0.00009$ | $0.01900$ | Baseline anthropometric measurement |
| **13**| **`gender`** | $0.00025 \pm 0.00015$ | $0.00008 \pm 0.00005$ | $0.02410$ | Marginal attribution (covaries with height and smoking) |
| **14**| **`ap_lo`** | $0.00022 \pm 0.00021$ | $0.00004 \pm 0.00006$ | $0.00669$ | Redundant with `ap_hi` and `map` in tree splitting |

### Key Observations:
1. **Unanimous Top-Tier Agreement**: Both permutation importance and SHAP rankings produce an identical Top 5 ordering: `ap_hi` $\gg$ `age` $\gg$ `cholesterol` $\gg$ `map` $\gg$ `bmi`.
2. **Systolic BP Sensitivity Under Permutation**: Permuting `ap_hi` collapses validation ROC-AUC by **$14.98$ percentage points** (from $0.797$ down to $0.647$), and increases Brier score error by $0.06288$. This large drop reflects heavy model structural dependence on systolic blood pressure under the independent permutation procedure, not clinical proof of singular biological dominance. Because independent permutation breaks the joint covariance between `ap_hi`, `ap_lo`, and `map`, the model encounters synthetic feature vectors where high `ap_hi` co-occurs with low `map`, amplifying predictive degradation.
3. **Correlation Splitting**: `ap_lo` exhibits a low standalone permutation importance ($0.00022$). This does not imply diastolic blood pressure lacks predictive information; rather, because `ap_hi`, `pulse_pressure`, and `map` already encode blood pressure elevation, tree splits using `ap_hi` and `map` capture the signal, rendering `ap_lo` redundant when permuted in isolation.

---

## 4. SHAP Global Distribution & Feature Effects

Generated figure: [BATCH3B_SHAP_SUMMARY.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/BATCH3B_SHAP_SUMMARY.png)  
Generated figure: [BATCH3B_SHAP_DEPENDENCE.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/BATCH3B_SHAP_DEPENDENCE.png)

### 4.1 SHAP Beeswarm Distribution Analysis
- **`ap_hi` (Systolic Blood Pressure)**: Exhibits an asymmetric positive spread in log-odds space. Lower values (blue points, $< 120\text{ mmHg}$) shift model margins downwards by up to $-1.3$ log-odds, whereas elevated values (red points, $\ge 140\text{ mmHg}$) shift log-odds upward by $+1.0$ to $+2.5$, corresponding to large increases in model odds.
- **`age`**: Demonstrates a continuous, smooth progression in log-odds space. Younger records ($< 45$ years) receive negative attributions (down to $-1.2$ log-odds), whereas older records ($> 55$ years) receive steady positive model-output contributions in log-odds space (up to $+0.8$).
- **`cholesterol`**: Categorical levels ($1=\text{normal}, 2=\text{above normal}, 3=\text{well above normal}$) show distinct discrete clustering in log-odds space. Level 1 exerts a moderate negative offset ($-0.3$ log-odds); Level 3 generates a substantial positive log-odds shift ($+0.6$ to $+0.9$ log-odds).
- **`active`**: While smaller in absolute magnitude, physically active status ($1$) consistently pushes the log-odds margin downwards across the cohort.

### 4.2 Bivariate Dependence & Model Transition Regions
- **Blood Pressure Transition Region**: The SHAP dependence curve for `ap_hi` exhibits a sharp transition across $130 - 140\text{ mmHg}$. Below $120\text{ mmHg}$, the SHAP attribution is consistently negative; above $140\text{ mmHg}$, model-output attribution rises steeply in log-odds space and flattens out around $180\text{ mmHg}$ due to tree leaf bounding.
- **Model Age Inflection**: SHAP values cross the zero-attribution baseline at approximately $52.5$ years of age in this dataset.
- **BMI Sensitivity Gradient**: `bmi` exhibits an upward positive trajectory above $28 - 30\text{ kg/m}^2$, accelerating as BMI exceeds $35\text{ kg/m}^2$.

---

## 5. Partial Dependence Analysis & Correlation Caveats

Generated figure: [BATCH3B_PARTIAL_DEPENDENCE.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/BATCH3B_PARTIAL_DEPENDENCE.png)

### 5.1 Marginal Response Curves
- **Age (Continuous)**: Marginal predicted probability rises steadily and monotonically from $35.6\%$ at age $40$ to $64.2\%$ at age $64$.
- **Cholesterol (Discrete Categorical)**: Evaluated strictly across discrete categories $1$, $2$, and $3$ without fractional interpolation. Marginal predicted probability increases monotonically from $45.1\%$ at Category 1 (normal), to $55.4\%$ at Category 2 (above normal), and $62.1\%$ at Category 3 (well above normal).

### 5.2 Critical Methodological Limitations & Feature Exclusion
> [!WARNING]
> **Correlated & Coupled Feature Exclusion**:
> Partial Dependence assumes feature independence: $p(x_S, x_C) = p(x_S)p(x_C)$. In this dataset, systolic blood pressure (`ap_hi`), diastolic blood pressure (`ap_lo`), pulse pressure, and mean arterial pressure (`map`) are mathematically coupled, as are `weight`, `height`, and `bmi`.
> 
> To prevent evaluating physiologically and mathematically impossible synthetic combinations (such as high SBP with low MAP, or discordant BMI), `ap_hi`, `map`, `ap_lo`, `pulse_pressure`, `weight`, and `bmi` were **strictly excluded** from PDP generation.
> 
> **Population Correlation Caveat**: Even after excluding mathematically coupled features, `age` and `cholesterol` may still be correlated with other features in the dataset. Consequently, PDP can evaluate combinations that are uncommon in the observed population. PDP curves represent marginal model responses holding other features fixed; they are descriptive model analyses, **NOT causal or clinical intervention simulations**.

---

## 6. Deterministic Validation Case Studies (Local Explanations)

Four representative cases were selected deterministically from the validation partition ($N = 10,500$) based on transparent criteria evaluating model predictions against dataset ground truth:

```
                                  True Class Label
                         Actual CVD (1)        Actual Healthy (0)
                      ┌─────────────────────┬─────────────────────┐
Predicted     Positive│  CASE 1:            │  CASE 3:            │
Class / Output(>=0.50)│  True Positive      │  False Positive     │
                      │  High Confidence    │  Divergent Pred     │
                      │  p = 92.51%         │  p = 92.75%         │
                      ├─────────────────────┼─────────────────────┤
              Negative│  CASE 4:            │  CASE 2:            │
              (< 0.50)│  False Negative     │  True Negative      │
                      │  Divergent Miss     │  High Confidence    │
                      │  p = 3.56%          │  p = 2.34%          │
                      └─────────────────────┴─────────────────────┘
```

Artifacts generated:
- [case_1_true_positive.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_1_true_positive.png) / [.json](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_1_true_positive.json)
- [case_2_true_negative.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_2_true_negative.png) / [.json](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_2_true_negative.json)
- [case_3_false_positive.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_3_false_positive.png) / [.json](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_3_false_positive.json)
- [case_4_false_negative.png](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_4_false_negative.png) / [.json](file:///Users/subhadip/Life%20OS%20/%5B01%5D%20-%20Workspaces/%5B01%5D-Coding/%5B01%5D%20-%20Projects/%5B02%5D%20-%20College/heartguard-ai/ml_cvd_70k/reports/individual_explanations/case_4_false_negative.json)

---

### Case Study Breakdown

| Case Study | Dataset Row Index | True Label | Predicted Prob | Log-Odds Margin | Top Model-Output Increasing Contributors | Top Model-Output Decreasing Contributors | Analytical Explanation |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- | :--- |
| **Case 1: True Positive** | **31462** | **1** | **$92.51\%$** | **$+2.513$** | `ap_hi = 150` (+1.08)<br>`age = 61.8` (+0.32)<br>`weight = 123` (+0.29) | `pulse_pressure = 51` (-0.003) | **Class 1 Agreement at Threshold 0.50**: High systolic blood pressure, advanced age, and high weight combine to push model log-odds margin far positive. Model prediction aligns with ground truth dataset label $\text{cardio} = 1$. |
| **Case 2: True Negative** | **19918** | **0** | **$2.34\%$** | **$-3.733$** | `smoke = 0` (+0.01)<br>`alco = 0` (+0.007) | `ap_hi = 90` (-1.27)<br>`age = 40.7` (-1.04)<br>`map = 70` (-0.73) | **Class 0 Agreement at Threshold 0.50**: Younger age and low blood pressure ($90/60\text{ mmHg}$) drive strong negative log-odds attributions, suppressing predicted probability below the dataset base rate. Model prediction aligns with ground truth dataset label $\text{cardio} = 0$. |
| **Case 3: False Positive** | **25150** | **0** | **$92.75\%$** | **$+2.549$** | `ap_hi = 160` (+0.89)<br>`cholesterol = 3` (+0.58)<br>`age = 63.4` (+0.47) | `active = 1` (-0.01) | **Class 1 Prediction for Actual Class 0**: Model outputs $p = 92.75\%$ for a record with ground truth label $\text{cardio} = 0$. Driven by high `ap_hi = 160`, `cholesterol = 3`, and `age = 63.4`, the model applies learned statistical associations. This divergence reflects model reliance on common positive model-output contributions rather than clinical discovery of undiagnosed disease. |
| **Case 4: False Negative** | **17857** | **1** | **$3.56\%$** | **$-3.298$** | `smoke = 0` (+0.01)<br>`alco = 0` (+0.008) | `ap_hi = 100` (-1.27)<br>`age = 39.7` (-0.92)<br>`map = 80` (-0.56) | **Class 0 Prediction for Actual Class 1**: Model outputs $p = 3.56\%$ for a record with ground truth label $\text{cardio} = 1$. Driven by low `ap_hi = 100`, young `age = 39.7`, and low `map = 80`, negative model-output contributions push the margin far negative ($-3.298$). This miss highlights the inherent limitation of predicting dataset outcomes from routine non-invasive screening covariates alone. |

---

## 7. Methodological Limitations & Interpretation Boundaries

1. **Association vs. Causation**:
   SHAP values, Permutation Importance, and Partial Dependence curves measure **statistical associations within the trained tree ensemble**. They do **NOT** establish biological causality. An attribution of $+1.08$ for `ap_hi = 150` does not mean reducing blood pressure by medication will linearly subtract $1.08$ from true medical risk in the real world.
2. **Preserving Distinction Between Model Output and Medical Risk**:
   SHAP values are additive in **log-odds space** ($\text{logit}(p)$), not in probability space. A positive SHAP value simply increases the model's mathematical output; it does not constitute clinical risk diagnosis. Because the sigmoid function is non-linear, a SHAP attribution of $+0.50$ adds substantially more probability when baseline probability is near $50\%$ than when baseline probability is near $5\%$ or $95\%$.
3. **Collinear Attribution Splitting**:
   When features are correlated (e.g. `ap_hi` with `map` and `ap_lo`, or `weight` with `bmi`), tree split algorithms can distribute split points across either feature. Standalone importance metrics may understate the joint contribution of correlated feature groups.
4. **Dataset Labels vs. Medical Diagnosis**:
   Predictions represent binary cardiovascular disease labels in an observational Kaggle dataset. A false positive indicates that the model predicted the positive class for a record whose actual dataset label is negative ($\text{cardio} = 0$). It does **not** signify the discovery of undiagnosed clinical disease. These models are not medical devices and must not be used for clinical decision-making.

---

## 8. Data-Isolation Compliance

Strict data-isolation was maintained and verified:
- **Loader**: `explain.py` and `test_explainability.py` import and call `get_train_val_splits()` from `src/train.py`.
- **Row-Selective Ingestion**: The data loader reads `split_indices.joblib` before CSV parsing and drops test rows at stream ingestion time (`skiprows`).
- **Test Isolation**: The held-out test partition ($N = 10,500$) was **never loaded, constructed, or processed**.
- **No Model Retraining**: The champion model artifact (`models/hist_gradient_boosting.joblib`) was loaded strictly in read-only mode.

---

## 9. Verification & Test Suite Results

### Explainability Test Suite (`tests/test_explainability.py`)
```bash
ml_cvd_70k/.venv/bin/pytest ml_cvd_70k/tests/test_explainability.py -v
```
```
ml_cvd_70k/tests/test_explainability.py::TestModelIntegrityAndFeatureOrdering::test_champion_model_is_valid_pipeline PASSED [  9%]
ml_cvd_70k/tests/test_explainability.py::TestModelIntegrityAndFeatureOrdering::test_feature_names_and_ordering PASSED [ 18%]
ml_cvd_70k/tests/test_explainability.py::TestModelIntegrityAndFeatureOrdering::test_transformed_feature_names_mapping PASSED [ 27%]
ml_cvd_70k/tests/test_explainability.py::TestSHAPAdditivityAndProperties::test_shap_tree_explainer_additivity_on_validation_sample PASSED [ 36%]
ml_cvd_70k/tests/test_explainability.py::TestSHAPAdditivityAndProperties::test_shap_values_are_strictly_finite PASSED [ 45%]
ml_cvd_70k/tests/test_explainability.py::TestSHAPAdditivityAndProperties::test_shap_handles_missing_measurements_cleanly PASSED [ 54%]
ml_cvd_70k/tests/test_explainability.py::TestGlobalImportanceAndPDP::test_pdp_dataframe_type_normalization PASSED [ 63%]
ml_cvd_70k/tests/test_explainability.py::TestGlobalImportanceAndPDP::test_revised_pdp_features_and_categorical_cholesterol PASSED [ 72%]
ml_cvd_70k/tests/test_explainability.py::TestGlobalImportanceAndPDP::test_select_deterministic_cases PASSED [ 81%]
ml_cvd_70k/tests/test_explainability.py::TestDataIsolationAndModelImmutability::test_explainability_loader_strictly_excludes_test_partition PASSED [ 90%]
ml_cvd_70k/tests/test_explainability.py::TestDataIsolationAndModelImmutability::test_champion_model_predictions_are_identical PASSED [100%]

============================== 11 passed in 15.61s ==============================
```

### Full ML Regression Test Suite (126/126 Passed)
```bash
ml_cvd_70k/.venv/bin/pytest ml_cvd_70k/tests -v
```
```
============================= 126 passed in 29.33s =============================
```

---

## 10. Immutability & Artifact Hash Verification

Baseline hashes recorded prior to Phase 2 were compared against post-execution hashes:

| Artifact Path | Expected Hash | Verified Post-Execution Hash | Status |
| :--- | :--- | :--- | :---: |
| `cardio_train.csv` | `21a705d23381b0dfd6a6416da701b490744f1fc3b47e9ff3db3968c420ffa10c` | `21a705d23381b0dfd6a6416da701b490744f1fc3b47e9ff3db3968c420ffa10c` | **MATCH** |
| `split_indices.joblib` | `3c5c5e3bae591d8098593c11440615501faa09b4ede99bd32d1d7b26b17e202a` | `3c5c5e3bae591d8098593c11440615501faa09b4ede99bd32d1d7b26b17e202a` | **MATCH** |
| `hist_gradient_boosting.joblib` | `f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d` | `f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d` | **MATCH** |
| `calibrated_sigmoid.joblib` | `1de84c32d3ce9f130878fbcdebec9365aacb6518a5b1f863a83c6b12f729cdf3` | `1de84c32d3ce9f130878fbcdebec9365aacb6518a5b1f863a83c6b12f729cdf3` | **MATCH** |
| `calibrated_isotonic.joblib` | `f155197d6f71c721d85adf075407057821c6612bc82c89944ac1eae3ff737b51` | `f155197d6f71c721d85adf075407057821c6612bc82c89944ac1eae3ff737b51` | **MATCH** |

---

## 11. Conclusions & Sign-Off

Batch 3B confirms that the champion `HistGradientBoostingClassifier` makes predictions driven by well-defined statistical relationships in the dataset:
1. **Systolic blood pressure (`ap_hi`), age, and cholesterol** are the top three features identified by both validation-set permutation importance and mean |SHAP| attribution.
2. The model exhibits non-linear model-output transition regions in log-odds space ($\text{SBP} \ge 140\text{ mmHg}$, $\text{age} \ge 55$).
3. Discordant predictions (False Positives and False Negatives) are fully explainable by the model's reliance on common positive- or negative-contributing covariates in the dataset rather than model failure or latent pathology.
4. The explainability module is reproducible, test-isolated, mathematically exact, and strictly audited against clinical overclaims.

*Batch 3B is formally completed and signed off.*
