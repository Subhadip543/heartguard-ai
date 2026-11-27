"""
CVD Assessment Persistence Service.

Coordinates authenticated 70K CVD inference (via the cached singleton
cvd_prediction_service) with PostgreSQL persistence, patient-scoped history
queries, and strict ownership verification.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.cvd_assessment import CvdAssessment
from app.models.patient import Patient
from app.services.cvd_prediction_service import cvd_prediction_service

logger = logging.getLogger(__name__)


def create_cvd_assessment(
    db: Session,
    patient: Patient,
    record_data: Dict[str, Any],
) -> CvdAssessment:
    """
    Execute CVD prediction using the cached predictor and persist the result
    for the authenticated patient.

    If prediction fails (e.g. 422 validation or 503 unavailable), no database
    write occurs. If database persistence fails, the transaction is rolled back
    and a sanitized HTTP 500 is raised.
    """
    prediction_result = cvd_prediction_service.predict_single(record_data)
    model_meta = prediction_result["model_metadata"]

    assessment = CvdAssessment(
        patient_id=patient.id,
        age=record_data["age"],
        gender=record_data["gender"],
        height=record_data.get("height"),
        weight=record_data.get("weight"),
        ap_hi=record_data.get("ap_hi"),
        ap_lo=record_data.get("ap_lo"),
        cholesterol=record_data["cholesterol"],
        gluc=record_data["gluc"],
        smoke=record_data["smoke"],
        alco=record_data["alco"],
        active=record_data["active"],
        prediction_probability=prediction_result["prediction_probability"],
        predicted_class=prediction_result["predicted_class"],
        threshold=prediction_result["threshold"],
        model_name=model_meta["model_name"],
        model_version=model_meta["model_version"],
        model_sha256=model_meta["model_sha256"],
        quality_flags=prediction_result["quality_flags"],
        features_processed=prediction_result.get("features_processed"),
    )

    try:
        db.add(assessment)
        db.commit()
        db.refresh(assessment)
        return assessment
    except Exception as exc:
        db.rollback()
        logger.error(
            "Database transaction failed while saving CVD assessment for patient_id=%s (%s).",
            patient.id,
            exc.__class__.__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create and save CVD assessment.",
        ) from exc


def get_cvd_assessment_history(
    db: Session,
    patient: Patient,
    limit: int = 10,
    offset: int = 0,
) -> Tuple[int, List[CvdAssessment]]:
    """
    Retrieve paginated CVD assessment history belonging strictly to the
    authenticated patient, ordered newest first.
    """
    try:
        base_query = select(CvdAssessment).where(
            CvdAssessment.patient_id == patient.id
        )

        total = (
            db.scalar(
                select(func.count()).select_from(base_query.subquery())
            )
            or 0
        )

        assessments = list(
            db.scalars(
                base_query
                .order_by(
                    CvdAssessment.created_at.desc(),
                    CvdAssessment.id.desc(),
                )
                .offset(offset)
                .limit(limit)
            ).all()
        )
        return total, assessments
    except Exception as exc:
        logger.error(
            "Database query failed while retrieving CVD assessment history for patient_id=%s (%s).",
            patient.id,
            exc.__class__.__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve CVD assessment history.",
        ) from exc


def get_cvd_assessment_by_id(
    db: Session,
    patient: Patient,
    assessment_id: int,
) -> CvdAssessment:
    """
    Retrieve a single persisted CVD assessment owned by the authenticated patient.

    Raises HTTP 404 for both nonexistent IDs and records belonging to another
    patient so existence is never disclosed.
    """
    try:
        assessment = db.scalar(
            select(CvdAssessment).where(
                CvdAssessment.id == assessment_id,
                CvdAssessment.patient_id == patient.id,
            )
        )
    except Exception as exc:
        logger.error(
            "Database query failed while retrieving CVD assessment for patient_id=%s (%s).",
            patient.id,
            exc.__class__.__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve CVD assessment.",
        ) from exc

    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found.",
        )

    return assessment
