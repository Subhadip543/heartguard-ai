# HeartGuard AI — FastAPI Integration Contract (Batch 5 Blueprint)

This document specifies the technical integration contract for serving the frozen `HistGradientBoosting` champion model via FastAPI in Batch 5.

---

## 1. Architectural Overview & Lifespan Management

### 1.1 Model Lifecycle: Singleton Lifespan Pattern
To guarantee zero per-request loading overhead and enforce cryptographic integrity checks at boot, the inference engine must be loaded once during the FastAPI application `lifespan`:

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from src.predict import HeartGuardPredictor, get_predictor

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: load model & verify SHA-256 against frozen champion
    predictor = get_predictor(verify_hash=True)
    app.state.predictor = predictor
    yield
    # Shutdown: clean up resources if needed
```

If the model file is missing or its SHA-256 digest fails verification, the application raises `ModelIntegrityError` immediately during startup and terminates before accepting traffic.

---

## 2. Pydantic v2 Schema Definitions

### 2.1 Request Models

```python
from typing import Annotated, List, Optional
from pydantic import BaseModel, Field, field_validator


class AssessmentRequest(BaseModel):
    """Input payload for a single tabular evaluation record."""

    age: Annotated[
        float,
        Field(
            description="Subject age in years (18–120) or days (>120 from raw dataset). Required.",
            examples=[54.0, 19724.0],
        ),
    ]
    gender: Annotated[
        int,
        Field(
            description="Demographic sex coding: 1 = Female coding, 2 = Male coding. Required.",
            examples=[1],
        ),
    ]
    height: Annotated[
        Optional[float],
        Field(
            default=None,
            description="Standing height in centimeters (cm). Domain: [120, 220]. If null or out-of-bounds, imputed with training median (165.0 cm).",
            examples=[165.0],
        ),
    ] = None
    weight: Annotated[
        Optional[float],
        Field(
            default=None,
            description="Body weight in kilograms (kg). Domain: [30, 250]. If null or out-of-bounds, imputed with training median (72.0 kg).",
            examples=[68.0],
        ),
    ] = None
    ap_hi: Annotated[
        Optional[float],
        Field(
            default=None,
            description="Systolic blood pressure (mmHg). Domain: [70, 250]. If null, out-of-bounds, or ap_hi <= ap_lo, imputed with training median (120.0 mmHg).",
            examples=[120.0],
        ),
    ] = None
    ap_lo: Annotated[
        Optional[float],
        Field(
            default=None,
            description="Diastolic blood pressure (mmHg). Domain: [40, 150]. If null, out-of-bounds, or ap_hi <= ap_lo, imputed with training median (80.0 mmHg).",
            examples=[80.0],
        ),
    ] = None
    cholesterol: Annotated[
        int,
        Field(
            description="Total cholesterol tier: 1 = Normal, 2 = Above Normal, 3 = Well Above Normal. Required.",
            examples=[1],
        ),
    ]
    gluc: Annotated[
        int,
        Field(
            description="Fasting blood glucose tier: 1 = Normal, 2 = Above Normal, 3 = Well Above Normal. Required.",
            examples=[1],
        ),
    ]
    smoke: Annotated[
        int,
        Field(
            description="Tobacco smoking status: 0 = Non-smoker, 1 = Smoker. Required.",
            examples=[0],
        ),
    ]
    alco: Annotated[
        int,
        Field(
            description="Alcohol consumption status: 0 = Non-drinker, 1 = Drinker. Required.",
            examples=[0],
        ),
    ]
    active: Annotated[
        int,
        Field(
            description="Regular physical activity: 0 = Inactive, 1 = Active. Required.",
            examples=[1],
        ),
    ]

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: int) -> int:
        if v not in (1, 2):
            raise ValueError("gender must be 1 (Female coding) or 2 (Male coding)")
        return v

    @field_validator("cholesterol", "gluc")
    @classmethod
    def validate_lab_tiers(cls, v: int, info) -> int:
        if v not in (1, 2, 3):
            raise ValueError(f"{info.field_name} must be 1 (Normal), 2 (Above Normal), or 3 (Well Above Normal)")
        return v

    @field_validator("smoke", "alco", "active")
    @classmethod
    def validate_binary_flags(cls, v: int, info) -> int:
        if v not in (0, 1):
            raise ValueError(f"{info.field_name} must be 0 or 1")
        return v

    @field_validator("age")
    @classmethod
    def validate_age(cls, v: float) -> float:
        norm = v / 365.25 if v > 120.0 else v
        if norm < 18.0 or norm > 120.0:
            raise ValueError("Age must evaluate to between 18 and 120 years")
        return v


class BatchAssessmentRequest(BaseModel):
    """Batch assessment request payload."""

    records: Annotated[
        List[AssessmentRequest],
        Field(
            min_length=1,
            max_length=500,
            description="List of 1 to 500 assessment records.",
        ),
    ]
```

---

### 2.2 Response Models

```python
class DataQualityFlags(BaseModel):
    """Physiological cleaning audit flags."""
    height_invalid: bool = Field(description="Height outside [120, 220] cm or null, imputed with median.")
    weight_invalid: bool = Field(description="Weight outside [30, 250] kg or null, imputed with median.")
    sbp_invalid: bool = Field(description="Systolic BP outside [70, 250] mmHg or null, imputed with median.")
    dbp_invalid: bool = Field(description="Diastolic BP outside [40, 150] mmHg or null, imputed with median.")
    bp_relationship_invalid: bool = Field(description="SBP <= DBP anomaly, both readings imputed with median.")
    any_measurement_imputed: bool = Field(description="True if any physiological measurement required median imputation.")


class ModelMetadataSummary(BaseModel):
    """Metadata regarding the inference champion model."""
    model_name: str = "HistGradientBoostingClassifier"
    model_version: str = "1.0.0"
    model_sha256: str = "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"
    decision_threshold: float = 0.50


class PredictionResponse(BaseModel):
    """Structured response for a single record evaluation."""
    prediction_probability: float = Field(description="Empirical probability of dataset target class 1 (cardio=1) in [0.0, 1.0].")
    predicted_class: int = Field(description="Binary classification at tau=0.50: 0 = Negative, 1 = Positive.")
    threshold: float = Field(default=0.50, description="Locked classification threshold.")
    quality_flags: DataQualityFlags
    features_processed: dict = Field(description="Snapshot of normalized inputs and derived features (BMI, PP, MAP).")
    model_metadata: ModelMetadataSummary
    disclaimer: str = Field(description="Mandatory research & educational prototype disclaimer.")


class BatchPredictionResponse(BaseModel):
    """Batch prediction response container."""
    results: List[PredictionResponse]
    total_records: int
    class_1_count: int = Field(description="Count of records classified as positive (cardio=1) at tau=0.50.")
    class_0_count: int = Field(description="Count of records classified as negative (cardio=0) at tau=0.50.")
```

---

## 3. API Endpoints Specification

### 3.1 `GET /health`
- **Purpose**: Liveness and model integrity check.
- **Success Code**: `200 OK`
- **Response Format**:
```json
{
  "status": "healthy",
  "model_name": "HistGradientBoostingClassifier",
  "model_version": "1.0.0",
  "model_sha256": "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d",
  "sha256_verified": true,
  "decision_threshold": 0.50,
  "framework": "scikit-learn 1.9.1"
}
```

### 3.2 `POST /predict`
- **Purpose**: Run classification inference for a single record.
- **Request Body**: `AssessmentRequest`
- **Success Code**: `200 OK`
- **Response Body**: `PredictionResponse`
- **Example Request**:
```json
{
  "age": 55.0,
  "gender": 2,
  "height": 175.0,
  "weight": 88.0,
  "ap_hi": 140.0,
  "ap_lo": 90.0,
  "cholesterol": 2,
  "gluc": 1,
  "smoke": 1,
  "alco": 0,
  "active": 1
}
```
- **Example Response**:
```json
{
  "prediction_probability": 0.6421,
  "predicted_class": 1,
  "threshold": 0.5,
  "quality_flags": {
    "height_invalid": false,
    "weight_invalid": false,
    "sbp_invalid": false,
    "dbp_invalid": false,
    "bp_relationship_invalid": false,
    "any_measurement_imputed": false
  },
  "features_processed": {
    "age": 55.0,
    "gender": 2.0,
    "height": 175.0,
    "weight": 88.0,
    "ap_hi": 140.0,
    "ap_lo": 90.0,
    "cholesterol": 2.0,
    "gluc": 1.0,
    "smoke": 1.0,
    "alco": 0.0,
    "active": 1.0,
    "bmi": 28.73,
    "pulse_pressure": 50.0,
    "map": 106.67
  },
  "model_metadata": {
    "model_name": "HistGradientBoostingClassifier",
    "model_version": "1.0.0",
    "model_sha256": "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d",
    "decision_threshold": 0.5
  },
  "disclaimer": "HeartGuard AI is an academic research prototype developed for educational and exploratory evaluation. Predictions reflect the empirical probability of dataset target class 1 (cardio=1) in the Kaggle Cardiovascular Disease dataset. They are not intended for clinical diagnosis, patient triage, medical decision-making, or replacement of professional medical consultation."
}
```

### 3.3 `POST /predict/batch`
- **Purpose**: High-throughput vectorized inference across up to 500 records.
- **Request Body**: `BatchAssessmentRequest`
- **Success Code**: `200 OK`
- **Response Body**: `BatchPredictionResponse`

### 3.4 `GET /metadata`
- **Purpose**: Expose full machine-readable model metadata (`models/model_metadata.json`).
- **Success Code**: `200 OK`

---

## 4. Error Handling & HTTP Status Standards

| HTTP Status | Trigger Condition | Response Body Schema |
| :--- | :--- | :--- |
| **`422 Unprocessable Entity`** | Field missing, invalid type, out-of-domain categorical value, non-integer categorical, age outside [18, 120] | Standard FastAPI/Pydantic validation error schema (`loc`, `msg`, `type`). |
| **`400 Bad Request`** | Malformed JSON syntax or empty batch records array | `{"detail": "Error description"}` |
| **`500 Internal Server Error`** | Unhandled internal exception during pipeline inference | `{"detail": "Internal inference error", "error_id": "<uuid>"}` |
| **`503 Service Unavailable`** | Model failed cryptographic SHA-256 verification or is missing at startup | `{"detail": "Model service unavailable: integrity verification failed"}` |

---

## 5. Security & Deployment Best Practices

1. **Isolation**: Service should run in a restricted container without write permissions to the `models/` directory.
2. **Rate Limiting**: Apply token-bucket rate limiting (e.g. 100 requests/minute per client IP) to protect compute resources.
3. **CORS Configuration**: Restrict allowed origins to designated frontend hosts (e.g. `localhost:3000` or production domain).
4. **Data Privacy**: No assessment records or prediction probabilities should be logged to disk or external services without explicit anonymization.
