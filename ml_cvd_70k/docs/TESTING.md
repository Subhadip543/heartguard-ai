# HeartGuard AI — Comprehensive Testing Suite & Quality Assurance

This document details the automated testing architecture, test suites, execution commands, and verified results for the `ml_cvd_70k` machine learning implementation.

---

## 1. Testing Strategy

The testing strategy is organized into four distinct automated layers using `pytest`:

```
           +---------------------------------------------+
           | 4. Data Partitioning & Leakage Tests        |
           |    (Non-overlapping, Stratified, Held-out)  |
           +---------------------------------------------+
                                  ^
                                  |
           +---------------------------------------------+
           | 3. Model Pipeline & Serialization Tests     |
           |    (Inference, Shapes, NaN Robustness)      |
           +---------------------------------------------+
                                  ^
                                  |
           +---------------------------------------------+
           | 2. Feature Engineering Tests                |
           |    (Formulas: BMI, Pulse Pressure, MAP)     |
           +---------------------------------------------+
                                  ^
                                  |
           +---------------------------------------------+
           | 1. Ingestion, Validation & Preprocessing    |
           |    (Outliers, Bounds, Missing Masking)      |
           +---------------------------------------------+
```

---

## 2. Test Suite Breakdown

### Suite 1: Data Pipeline Tests (`tests/test_data_pipeline.py`) — 48 Tests

1. **Schema & Domain Validation** (`TestDataValidation`):
   - Confirms real raw dataset exists and passes full schema validation.
   - Asserts missing required columns trigger schema rejection.
   - Asserts unexpected additional columns trigger rejection.
   - Verifies raw null value detection.
   - Verifies duplicate ID detection.
   - Tests categorical boundary enforcement across all columns (`gender`, `cholesterol`, `gluc`, `smoke`, `alco`, `active`, `cardio`) using synthetic out-of-range inputs.
   - Verifies age bounds (rejects negative ages or ages $> 120$ years).
2. **Preprocessing & Measurement Cleaning** (`TestPreprocessing`):
   - Verifies age division by $365.25$.
   - Asserts input DataFrame immutability (deep copy preservation).
   - Tests height boundary invalidation ($< 120$ or $> 220\text{ cm} \to \text{NaN}$).
   - Tests weight boundary invalidation ($< 30$ or $> 250\text{ kg} \to \text{NaN}$).
   - Tests systolic blood pressure boundary invalidation ($< 70$ or $> 250\text{ mmHg} \to \text{NaN}$).
   - Tests diastolic blood pressure boundary invalidation ($< 40$ or $> 150\text{ mmHg} \to \text{NaN}$).
   - Tests paired hemodynamic consistency: when $\text{ap\_hi} \le \text{ap\_lo}$, both readings become `NaN`.
   - Confirms `id` is stripped and target `cardio` is separated.
3. **Feature Engineering** (`TestFeatureEngineering`):
   - Verifies BMI formula with hand-calculated examples ($65\text{ kg} / (1.65\text{ m})^2 = 23.8751$).
   - Verifies Pulse Pressure formula with hand-calculated examples ($120 - 80 = 40.0$).
   - Verifies MAP formula with hand-calculated examples ($(120 + 2 \times 80) / 3 = 93.3333$).
   - Confirms output shape has exactly 14 features matching expected names.
   - Tests missing value propagation from invalid base measurements to derived indicators.
   - Confirms absence of audit flags and target in feature matrix `X`.

### Suite 2: Model Pipeline Tests (`tests/test_model_pipeline.py`) — 40 Tests

Tested across all 5 saved model artifacts:
- `logistic_regression_baseline.joblib`
- `random_forest_baseline.joblib`
- `logistic_regression_tuned.joblib`
- `random_forest_tuned.joblib`
- `hist_gradient_boosting.joblib`

1. **Loading & Deserialization**:
   - Asserts all 5 `.joblib` files exist on disk and deserialize into scikit-learn Pipelines.
   - Verifies existence of `.predict()` and `.predict_proba()` methods.
2. **Inference & Probabilities**:
   - Asserts output shapes: `(N,)` for class predictions, `(N, 2)` for probabilities.
   - Confirms predictions strictly belong to binary set $\{0, 1\}$.
   - Confirms probabilities are finite, strictly bounded within $[0.0, 1.0]$, and row-sum to $1.0$.
3. **Robustness to Missing Measurements**:
   - Tests input samples with `NaN` in height, weight, ap_hi, ap_lo, pulse_pressure, and map. Confirms median imputers process them cleanly without error.
   - Tests missing `gender` handling via most-frequent mode imputation.
   - Asserts missing required columns raise descriptive exceptions.
4. **Serialization Stability**:
   - Tests loading saved models, predicting, re-serializing to a temporary file, reloading, and confirming identical predictions ($10^{-7}$ numerical tolerance).

### Suite 3: Data Splitting & Leakage Tests (`tests/test_data_splitting.py`) — 7 Tests

1. **Partition Sizing**: Confirms Train = $49,000$, Val = $10,500$, Test = $10,500$.
2. **Index Uniqueness**: Confirms zero duplicates within any split index list.
3. **Mutual Exclusivity**: Confirms empty pairwise intersections:
   $$\text{Train} \cap \text{Val} = \emptyset, \quad \text{Train} \cap \text{Test} = \emptyset, \quad \text{Val} \cap \text{Test} = \emptyset$$
4. **Full Coverage**: Confirms union covers all 70,000 raw indices.
5. **Stratification Consistency**: Verifies positive target ratio matches global $49.97\%$ across all three partitions ($24,485$ train, $5,247$ val, $5,247$ test).
6. **Determinism**: Asserts calling split functions repeatedly yields identical DataFrames.
7. **Persistence Match**: Asserts in-memory splits match `data/processed/split_indices.joblib`.

---

## 3. Execution Commands & Actual Results

### Command

```bash
source ml_cvd_70k/.venv/bin/activate
pytest ml_cvd_70k/tests -v
```

### Verified Test Run Output

```
============================= test session starts ==============================
platform darwin -- Python 3.13.7, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/subhadip/Life OS /[01] - Workspaces/[01]-Coding/[01] - Projects/[02] - College/heartguard-ai
plugins: platformdirs-4.14.8, anyio-4.16.0
collected 95 items

ml_cvd_70k/tests/test_data_pipeline.py ................................................ [ 50%]
ml_cvd_70k/tests/test_data_splitting.py .......                                         [ 57%]
ml_cvd_70k/tests/test_model_pipeline.py ........................................        [100%]

============================== 95 passed in 17.21s ==============================
```

- **Total Tests Executed**: 95
- **Passed**: 95
- **Failed**: 0
- **Skipped**: 0
- **Execution Time**: 17.21 seconds

---

## 4. Known Untested Areas (Future Work)

1. **Held-Out Test Set Inference**: Intentionally untested. The test set ($N = 10,500$) is held out to prevent bias before formal independent evaluation.
2. **Multi-Platform Operating System Matrix**: Tests executed under macOS (Apple Silicon / Darwin); automated CI/CD runners across Ubuntu Linux and Windows x86_64 have not yet been configured.
3. **Formal Probability Calibration Curves**: Brier scores and reliability curves (`sklearn.calibration.calibration_curve`) require implementation in Batch 3.
4. **FastAPI Endpoint Latency & Stress Testing**: API serving and load testing belong to the deployment phase.
