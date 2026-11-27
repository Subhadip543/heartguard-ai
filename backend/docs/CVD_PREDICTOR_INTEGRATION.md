# HeartGuard AI — CVD Predictor & Persistence Integration Guide (Batches 5 & 6)

## 1. Overview

This document details the integration of the frozen 70,000-record Cardiovascular Disease (CVD) machine learning pipeline (`ml_cvd_70k`) into the existing HeartGuard FastAPI backend, including both stateless inference endpoints (Batch 5) and authenticated PostgreSQL assessment persistence & history endpoints (Batch 6).

The integrated champion is the frozen **HistGradientBoostingClassifier** (Batch 3D unblinded evaluation champion), evaluated and locked at decision threshold $\tau = 0.50$.

All endpoints strictly adhere to **neutral, non-diagnostic dataset-class terminology** and include mandatory research/educational prototype disclaimers. The existing legacy Cleveland endpoints (`/api/v1/predict`, `/api/v1/assessments`) and `assessments` table remain completely unaltered.

---

## 2. Architecture & File Structure

```text
backend/
├── app/
│   ├── api/v1/
│   │   ├── endpoints/
│   │   │   ├── cvd_predict.py             # Stateless /api/v1/cvd inference endpoints
│   │   │   ├── cvd_assessments.py         # Authenticated /api/v1/cvd/assessments endpoints
│   │   │   └── ...                        # Preserved legacy endpoints (assessments, predict, auth, etc.)
│   │   └── router.py                      # Router aggregation
│   ├── core/
│   │   ├── config.py                      # ML_CVD_DIR and ML_CVD_MODEL_PATH configuration
│   │   └── dependencies.py                # JWT Bearer authentication (get_current_patient)
│   ├── db/
│   │   └── init_db.py                     # Imports all ORM models for Base.metadata.create_all
│   ├── models/
│   │   ├── __init__.py                    # Exports Patient, Assessment, CvdAssessment, PasswordResetToken
│   │   └── cvd_assessment.py              # SQLAlchemy model mapped to cvd_assessments
│   ├── schemas/
│   │   └── cvd_prediction.py              # Pydantic v2 stateless & persistence schemas
│   ├── services/
│   │   ├── cvd_prediction_service.py      # Thread-safe singleton predictor service
│   │   └── cvd_assessment_service.py      # Prediction + DB transaction & ownership service
│   └── main.py                            # Lifespan startup hook initializing singleton predictor
├── migrations/
│   ├── 001_create_password_reset_tokens.sql
│   ├── 002_add_patient_optional_profile_fields.sql
│   └── 003_create_cvd_assessments.sql     # Idempotent DDL for cvd_assessments
├── docs/
│   └── CVD_PREDICTOR_INTEGRATION.md       # Integration guide & contract reference
└── tests/
    └── integration/
        ├── test_cvd_predict.py            # Stateless predictor tests (34 tests)
        └── test_cvd_assessments.py        # Authenticated persistence tests (11 tests)
```

The model artifact is loaded directly from its frozen location in `ml_cvd_70k/models/hist_gradient_boosting.joblib` without duplication or relocation.

---

## 3. Predictor Lifecycle & Loading Strategy

- **Startup Initialization**: The predictor is loaded **once** during FastAPI application lifespan (`app/main.py`), computing and verifying the SHA-256 digest against the frozen champion hash.
- **State Storage**: The active predictor is stored on `app.state.cvd_predictor` and accessed via the thread-safe `cvd_prediction_service` singleton.
- **Zero Per-Request Reloading**: Both stateless prediction routes and authenticated persistence routes reuse this cached predictor instance.
- **Graceful Failure Isolation**: If the model artifact is absent or fails cryptographic verification, the service transitions to `unavailable` and returns `HTTP 503 Service Unavailable`.

---

## 4. Stateless Inference Endpoints Reference

### 4.1 Single Prediction (`POST /api/v1/cvd/predict`)
- Evaluates a single `CvdAssessmentRequest` record without database persistence.
- Returns `CvdPredictionResponse` (`HTTP 200`).

### 4.2 Batch Prediction (`POST /api/v1/cvd/predict/batch`)
- Vectorized inference for 1 to 500 `CvdAssessmentRequest` records.
- Returns `CvdBatchPredictionResponse` (`HTTP 200`).

### 4.3 Health & Integrity Check (`GET /api/v1/cvd/health`)
- Reports status (`"healthy"` / `"degraded"` / `"unavailable"`), model version, `sha256_verified`, and threshold.

### 4.4 Model Card & Training Metadata (`GET /api/v1/cvd/metadata`)
- Returns full `ml_cvd_70k/models/model_metadata.json`.

---

## 5. Authenticated Persistence & History Endpoints

All persistence endpoints require a valid Bearer JWT issued by `/api/v1/auth/login` (`Authorization: Bearer <token>`), enforced via `get_current_patient`.

### 5.1 Create & Persist Assessment (`POST /api/v1/cvd/assessments`)

- **Authentication**: Mandatory (`401 Unauthorized` if missing/invalid).
- **Request Body**: `CvdAssessmentRequest`
```json
{
  "age": 54.0,
  "gender": 1,
  "height": 165.0,
  "weight": 68.0,
  "ap_hi": 122.0,
  "ap_lo": 80.0,
  "cholesterol": 1,
  "gluc": 1,
  "smoke": 0,
  "alco": 0,
  "active": 1
}
```
- **Response (`201 Created`)**: `CvdAssessmentDetailResponse`
```json
{
  "id": 1,
  "patient_id": 42,
  "age": 54.0,
  "gender": 1,
  "height": 165.0,
  "weight": 68.0,
  "ap_hi": 122.0,
  "ap_lo": 80.0,
  "cholesterol": 1,
  "gluc": 1,
  "smoke": 0,
  "alco": 0,
  "active": 1,
  "prediction_probability": 0.2841,
  "predicted_class": 0,
  "threshold": 0.5,
  "model_name": "HistGradientBoostingClassifier",
  "model_version": "1.0.0",
  "model_sha256": "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d",
  "quality_flags": {
    "height_invalid": false,
    "weight_invalid": false,
    "sbp_invalid": false,
    "dbp_invalid": false,
    "bp_relationship_invalid": false,
    "any_measurement_imputed": false
  },
  "features_processed": {
    "age": 54.0,
    "gender": 1.0,
    "height": 165.0,
    "weight": 68.0,
    "ap_hi": 122.0,
    "ap_lo": 80.0,
    "cholesterol": 1.0,
    "gluc": 1.0,
    "smoke": 0.0,
    "alco": 0.0,
    "active": 1.0,
    "bmi": 24.98,
    "pulse_pressure": 42.0,
    "map": 94.0
  },
  "disclaimer": "HeartGuard AI is an academic research prototype developed for educational and exploratory evaluation. Predictions reflect the empirical probability of dataset target class 1 (cardio=1) in the Kaggle Cardiovascular Disease dataset. They are not intended for clinical diagnosis, patient triage, medical decision-making, or replacement of professional medical consultation.",
  "created_at": "2026-11-24T17:50:00Z"
}
```
- **Transaction Safety**: Inference executes first. On validation (`422`) or model unavailability (`503`), no database insert occurs. If database persistence fails, the transaction is rolled back and a sanitized `500` error is returned.

### 5.2 List Patient Assessment History (`GET /api/v1/cvd/assessments`)

- **Authentication**: Mandatory (`401 Unauthorized` if missing/invalid).
- **Query Parameters**:
  - `limit`: integer in `[1, 100]` (default `10`).
  - `offset`: integer `>= 0` (default `0`).
- **Sorting**: Ordered newest first (`created_at DESC, id DESC`).
- **Privacy Guarantee**: History summary items **exclude raw health input measurements** and `patient_id`.
- **Response (`200 OK`)**: `CvdAssessmentHistoryResponse`
```json
{
  "total": 1,
  "limit": 10,
  "offset": 0,
  "assessments": [
    {
      "id": 1,
      "created_at": "2026-11-24T17:50:00Z",
      "prediction_probability": 0.2841,
      "predicted_class": 0,
      "threshold": 0.5,
      "model_name": "HistGradientBoostingClassifier",
      "model_version": "1.0.0",
      "model_sha256": "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d",
      "quality_flags": {
        "height_invalid": false,
        "weight_invalid": false,
        "sbp_invalid": false,
        "dbp_invalid": false,
        "bp_relationship_invalid": false,
        "any_measurement_imputed": false
      }
    }
  ]
}
```

### 5.3 Retrieve Single Assessment (`GET /api/v1/cvd/assessments/{assessment_id}`)

- **Authentication & Ownership**: Mandatory (`401` if unauthenticated). Queries strictly enforce `CvdAssessment.id == assessment_id AND CvdAssessment.patient_id == current_patient.id`.
- **Non-Disclosure Policy**: Both nonexistent IDs and records belonging to other patients return `404 Not Found` (`{"detail": "Assessment not found."}`) so record existence is never disclosed across accounts.
- **Response (`200 OK`)**: `CvdAssessmentDetailResponse`.

---

## 6. Database Table Structure (`cvd_assessments`)

Defined in `backend/app/models/cvd_assessment.py` and `backend/migrations/003_create_cvd_assessments.sql`:

| Column | PostgreSQL Type | Nullable | Constraints / Purpose |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` (`INTEGER`) | `NO` | `PRIMARY KEY`, indexed (`ix_cvd_assessments_id`) |
| `patient_id` | `INTEGER` | `NO` | `REFERENCES patients(id) ON DELETE CASCADE`, indexed (`ix_cvd_assessments_patient_id`) |
| `age` | `DOUBLE PRECISION` | `NO` | Validated input age (years or days) |
| `gender` | `INTEGER` | `NO` | Sex coding (`1` or `2`) |
| `height` | `DOUBLE PRECISION` | `YES` | Height in cm (nullable preserved) |
| `weight` | `DOUBLE PRECISION` | `YES` | Weight in kg (nullable preserved) |
| `ap_hi` | `DOUBLE PRECISION` | `YES` | Systolic BP in mmHg (nullable preserved) |
| `ap_lo` | `DOUBLE PRECISION` | `YES` | Diastolic BP in mmHg (nullable preserved) |
| `cholesterol` | `INTEGER` | `NO` | Tier `1..3` |
| `gluc` | `INTEGER` | `NO` | Tier `1..3` |
| `smoke` | `INTEGER` | `NO` | `0` or `1` |
| `alco` | `INTEGER` | `NO` | `0` or `1` |
| `active` | `INTEGER` | `NO` | `0` or `1` |
| `prediction_probability` | `DOUBLE PRECISION` | `NO` | Class-1 estimated probability |
| `predicted_class` | `INTEGER` | `NO` | Binary prediction at $\tau = 0.50$ |
| `threshold` | `DOUBLE PRECISION` | `NO` | Decision threshold (`0.50`) |
| `model_name` | `VARCHAR(100)` | `NO` | Model identifier |
| `model_version` | `VARCHAR(50)` | `NO` | Model version (`"1.0.0"`) |
| `model_sha256` | `VARCHAR(64)` | `NO` | Verified SHA-256 digest |
| `quality_flags` | `JSONB` (SQLite `JSON`) | `NO` | Cleaning & imputation audit flags |
| `features_processed` | `JSONB` (SQLite `JSON`) | `YES` | Normalized input & derived feature snapshot |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NO` | `DEFAULT NOW()`, composite index `ix_cvd_assessments_patient_created` (`patient_id`, `created_at`) |

---

## 7. SQL Migration & Rollback Procedures

This project uses numbered, idempotent SQL migrations in `backend/migrations/`. **Never run production DDL unapproved.**

### 7.1 Local Development Migration Execution
Ensure your local PostgreSQL instance is running and `patients` already exists (or run `init_db`), then apply migration `003`:
```bash
psql postgresql://localhost:5432/heartguard_db -v ON_ERROR_STOP=1 -f backend/migrations/003_create_cvd_assessments.sql
```
*(Or for a fresh empty local database, `PYTHONPATH=backend backend/.venv/bin/python -m app.db.init_db` creates all tables including `cvd_assessments` via `Base.metadata.create_all`.)*

### 7.2 Production Render PostgreSQL Execution (Manual Post-Approval)
After code deployment is approved and ready for production rollout:
1. Obtain the **External Database URL** (or run from Render Shell using the internal `DATABASE_URL`) from the Render PostgreSQL dashboard.
2. Take/verify an automated PostgreSQL snapshot/backup in Render before applying schema changes.
3. Run the idempotent migration script against Render PostgreSQL:
   ```bash
   psql "$RENDER_DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/migrations/003_create_cvd_assessments.sql
   ```
4. Verify the table and indexes without modifying existing tables:
   ```sql
   \d cvd_assessments
   SELECT count(*) FROM assessments; -- confirms legacy table unaffected
   ```

### 7.3 Safe Rollback SQL Procedure
If `cvd_assessments` must be reverted cleanly (drops only the new table and its indexes; leaves `patients` and `assessments` untouched):
```sql
BEGIN;

DROP INDEX IF EXISTS ix_cvd_assessments_patient_created;
DROP INDEX IF EXISTS ix_cvd_assessments_patient_id;
DROP INDEX IF EXISTS ix_cvd_assessments_id;
DROP TABLE IF EXISTS cvd_assessments;

COMMIT;
```

---

## 8. Error Handling & HTTP Status Codes

| Code | Condition | Response / Behavior |
| :--- | :--- | :--- |
| `200 OK` | Valid stateless prediction, health, metadata, history, or detail lookup | Returns requested JSON payload. |
| `201 Created` | Authenticated CVD assessment inferred and persisted | Returns saved `CvdAssessmentDetailResponse`. |
| `401 Unauthorized` | Missing, malformed, or expired JWT on `/cvd/assessments*` | Returns `{"detail": "Authentication required or token is invalid."}`. |
| `404 Not Found` | Nonexistent `assessment_id` or record owned by another patient | Returns `{"detail": "Assessment not found."}` (no existence leakage). |
| `422 Unprocessable Entity` | Schema violation, invalid domain/fractional categorical, invalid pagination, or extra field | Returns Pydantic validation error without running inference or DB writes. |
| `503 Service Unavailable` | Predictor uninitialized, missing artifact, or SHA-256 verification failure | Returns `{"detail": "CVD prediction model is currently unavailable."}` without DB writes. |
| `500 Internal Server Error` | Unexpected prediction error or database transaction failure | Rolls back DB transaction; returns sanitized detail without leaking SQL, file paths, or tracebacks. |

---

## 9. Verification Commands

### 9.1 Run Full Backend Integration Suite
```bash
PYTHONPATH=backend backend/.venv/bin/pytest backend/tests/ -v
```

### 9.2 Run ML CVD 70k Tests
```bash
ml_cvd_70k/.venv/bin/pytest ml_cvd_70k/tests/ -q
```

### 9.3 Verify Model Artifact Hash
```bash
python3 -c "
import hashlib
with open('ml_cvd_70k/models/hist_gradient_boosting.joblib', 'rb') as f:
    digest = hashlib.sha256(f.read()).hexdigest()
assert digest == 'f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d'
print('Verified:', digest)
"
```
