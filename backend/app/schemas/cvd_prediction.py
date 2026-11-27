"""
Pydantic v2 schemas for the frozen 70k CVD ML predictor integration.

Strictly follows ml_cvd_70k/docs/FASTAPI_INTEGRATION_CONTRACT.md with neutral,
non-diagnostic terminology.
"""

from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


CVD_RESEARCH_DISCLAIMER = (
    "HeartGuard AI is an academic research prototype developed for educational "
    "and exploratory evaluation. Predictions reflect the empirical probability "
    "of dataset target class 1 (cardio=1) in the Kaggle Cardiovascular Disease dataset. "
    "They are not intended for clinical diagnosis, patient triage, medical decision-making, "
    "or replacement of professional medical consultation."
)


class CvdAssessmentRequest(BaseModel):
    """Input payload for a single tabular CVD evaluation record."""

    model_config = ConfigDict(extra="forbid")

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
    def validate_gender(cls, v: Any) -> int:
        try:
            fv = float(v)
            if not fv.is_integer():
                raise ValueError()
            iv = int(fv)
        except (ValueError, TypeError, OverflowError):
            raise ValueError("gender must be 1 (Female coding) or 2 (Male coding)")
        if iv not in (1, 2):
            raise ValueError("gender must be 1 (Female coding) or 2 (Male coding)")
        return iv

    @field_validator("cholesterol", "gluc")
    @classmethod
    def validate_lab_tiers(cls, v: Any, info) -> int:
        try:
            fv = float(v)
            if not fv.is_integer():
                raise ValueError()
            iv = int(fv)
        except (ValueError, TypeError, OverflowError):
            raise ValueError(f"{info.field_name} must be 1 (Normal), 2 (Above Normal), or 3 (Well Above Normal)")
        if iv not in (1, 2, 3):
            raise ValueError(f"{info.field_name} must be 1 (Normal), 2 (Above Normal), or 3 (Well Above Normal)")
        return iv

    @field_validator("smoke", "alco", "active")
    @classmethod
    def validate_binary_flags(cls, v: Any, info) -> int:
        try:
            fv = float(v)
            if not fv.is_integer():
                raise ValueError()
            iv = int(fv)
        except (ValueError, TypeError, OverflowError):
            raise ValueError(f"{info.field_name} must be 0 or 1")
        if iv not in (0, 1):
            raise ValueError(f"{info.field_name} must be 0 or 1")
        return iv

    @field_validator("age")
    @classmethod
    def validate_age(cls, v: float) -> float:
        norm = v / 365.25 if v > 120.0 else v
        if norm < 18.0 or norm > 120.0:
            raise ValueError("Age must evaluate to between 18 and 120 years")
        return v


class CvdBatchAssessmentRequest(BaseModel):
    """Batch assessment request payload."""

    model_config = ConfigDict(extra="forbid")

    records: Annotated[
        List[CvdAssessmentRequest],
        Field(
            min_length=1,
            max_length=500,
            description="List of 1 to 500 assessment records.",
        ),
    ]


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


class CvdPredictionResponse(BaseModel):
    """Structured response for a single record evaluation."""

    prediction_probability: float = Field(
        description="Model-estimated probability of dataset target class 1 (cardio=1) in [0.0, 1.0]."
    )
    predicted_class: int = Field(description="Binary classification at tau=0.50: 0 = Negative, 1 = Positive.")
    threshold: float = Field(default=0.50, description="Locked classification threshold.")
    quality_flags: DataQualityFlags
    features_processed: Dict[str, Optional[float]] = Field(
        description="Snapshot of normalized inputs and derived features (BMI, PP, MAP)."
    )
    model_metadata: ModelMetadataSummary
    disclaimer: str = Field(description="Mandatory research & educational prototype disclaimer.")


class CvdBatchPredictionResponse(BaseModel):
    """Batch prediction response container."""

    results: List[CvdPredictionResponse]
    total_records: int
    class_1_count: int = Field(description="Count of records classified as positive (cardio=1) at tau=0.50.")
    class_0_count: int = Field(description="Count of records classified as negative (cardio=0) at tau=0.50.")


class CvdHealthResponse(BaseModel):
    """Healthcheck and integrity response for the CVD predictor."""

    status: str
    model_name: str
    model_version: str
    model_sha256: str
    sha256_verified: bool
    decision_threshold: float
    framework: str = "scikit-learn 1.9.1"


class CvdAssessmentHistoryItem(BaseModel):
    """Summary entry for authenticated CVD assessment history listings."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    prediction_probability: float = Field(
        description="Model-estimated empirical probability of dataset target class 1 (cardio=1) in [0.0, 1.0]."
    )
    predicted_class: int = Field(
        description="Binary classification at locked threshold tau=0.50: 0 = Class 0, 1 = Class 1."
    )
    threshold: float = Field(description="Locked decision threshold used for classification.")
    model_name: str
    model_version: str
    model_sha256: str
    quality_flags: DataQualityFlags


class CvdAssessmentHistoryResponse(BaseModel):
    """Paginated patient history response for persisted CVD assessments."""

    total: int
    limit: int
    offset: int
    assessments: List[CvdAssessmentHistoryItem]


class CvdAssessmentDetailResponse(BaseModel):
    """Detailed representation of a persisted CVD assessment record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int

    age: float
    gender: int
    height: Optional[float] = None
    weight: Optional[float] = None
    ap_hi: Optional[float] = None
    ap_lo: Optional[float] = None
    cholesterol: int
    gluc: int
    smoke: int
    alco: int
    active: int

    prediction_probability: float = Field(
        description="Model-estimated empirical probability of dataset target class 1 (cardio=1) in [0.0, 1.0]."
    )
    predicted_class: int = Field(
        description="Binary classification at locked threshold tau=0.50: 0 = Class 0, 1 = Class 1."
    )
    threshold: float = Field(description="Locked decision threshold used for classification.")
    model_name: str
    model_version: str
    model_sha256: str
    quality_flags: DataQualityFlags
    features_processed: Optional[Dict[str, Optional[float]]] = Field(
        default=None,
        description="Snapshot of normalized inputs and derived features (BMI, PP, MAP).",
    )
    disclaimer: str = Field(
        default=CVD_RESEARCH_DISCLAIMER,
        description="Mandatory research & educational prototype disclaimer.",
    )
    created_at: datetime
