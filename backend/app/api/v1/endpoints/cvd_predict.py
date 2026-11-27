"""
CVD Prediction Endpoints.

Exposes the frozen 70k CVD ML model (HistGradientBoosting champion) via
namespaced, non-diagnostic REST endpoints.
"""

from typing import Any, Dict

from fastapi import APIRouter, status

from app.schemas.cvd_prediction import (
    CvdAssessmentRequest,
    CvdBatchAssessmentRequest,
    CvdBatchPredictionResponse,
    CvdHealthResponse,
    CvdPredictionResponse,
)
from app.services.cvd_prediction_service import cvd_prediction_service

router = APIRouter(prefix="/cvd", tags=["CVD Prediction"])


@router.post(
    "/predict",
    response_model=CvdPredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Single-record CVD dataset target classification",
    description=(
        "Evaluates a single tabular record using the frozen HistGradientBoosting champion model. "
        "Returns the model-estimated probability of dataset target class 1 (cardio=1), "
        "classification at tau=0.50, physiological cleaning audit flags, and research disclaimer."
    ),
)
def predict_cvd_single(request: CvdAssessmentRequest) -> CvdPredictionResponse:
    """Predict dataset target class probability for a single record."""
    data = request.model_dump()
    result = cvd_prediction_service.predict_single(data)
    return CvdPredictionResponse.model_validate(result)


@router.post(
    "/predict/batch",
    response_model=CvdBatchPredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch CVD dataset target classification",
    description=(
        "Evaluates up to 500 tabular records in a vectorized batch using the frozen "
        "HistGradientBoosting champion model. Returns structured predictions and summary counts."
    ),
)
def predict_cvd_batch(request: CvdBatchAssessmentRequest) -> CvdBatchPredictionResponse:
    """Predict dataset target class probabilities for a batch of records."""
    records = [record.model_dump() for record in request.records]
    result = cvd_prediction_service.predict_batch(records)
    return CvdBatchPredictionResponse.model_validate(result)


@router.get(
    "/health",
    response_model=CvdHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="CVD predictor health and cryptographic integrity status",
    description=(
        "Reports the operational health, champion model version, SHA-256 digest, "
        "cryptographic verification status, and classification threshold."
    ),
)
def get_cvd_health() -> CvdHealthResponse:
    """Get CVD predictor health and integrity verification info."""
    health_info = cvd_prediction_service.get_health()
    return CvdHealthResponse.model_validate(health_info)


@router.get(
    "/metadata",
    status_code=status.HTTP_200_OK,
    summary="CVD model card and training metadata",
    description="Returns the complete JSON metadata for the frozen HistGradientBoosting champion model.",
)
def get_cvd_metadata() -> Dict[str, Any]:
    """Get complete model training and evaluation metadata."""
    return cvd_prediction_service.get_metadata()
