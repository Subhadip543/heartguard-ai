"""
Authenticated CVD Assessment Persistence & History Endpoints.

Provides authenticated creation, patient-scoped paginated history retrieval,
and ownership-enforced single-record lookup for the frozen 70K CVD model.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_patient
from app.db.session import get_db
from app.models.patient import Patient
from app.schemas.cvd_prediction import (
    CvdAssessmentDetailResponse,
    CvdAssessmentHistoryItem,
    CvdAssessmentHistoryResponse,
    CvdAssessmentRequest,
)
from app.services.cvd_assessment_service import (
    create_cvd_assessment,
    get_cvd_assessment_by_id,
    get_cvd_assessment_history,
)

router = APIRouter(prefix="/cvd/assessments", tags=["CVD Assessments"])


@router.post(
    "",
    response_model=CvdAssessmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and persist an authenticated CVD assessment",
    description=(
        "Evaluates a single record with the cached frozen HistGradientBoosting model "
        "and saves the inputs, estimated class-1 probability, quality flags, and model "
        "metadata for the authenticated patient."
    ),
)
def create_patient_cvd_assessment(
    request: CvdAssessmentRequest,
    current_patient: Patient = Depends(get_current_patient),
    db: Session = Depends(get_db),
) -> CvdAssessmentDetailResponse:
    """Run CVD prediction and persist the record for the authenticated patient."""
    record_data = request.model_dump()
    saved = create_cvd_assessment(
        db=db,
        patient=current_patient,
        record_data=record_data,
    )
    return CvdAssessmentDetailResponse.model_validate(saved)


@router.get(
    "",
    response_model=CvdAssessmentHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated patient's CVD assessment history",
    description=(
        "Returns a paginated summary list of persisted CVD assessments belonging exclusively "
        "to the authenticated patient, sorted newest first without raw health inputs."
    ),
)
def list_patient_cvd_assessments(
    current_patient: Patient = Depends(get_current_patient),
    db: Session = Depends(get_db),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> CvdAssessmentHistoryResponse:
    """Retrieve paginated CVD assessment history for the authenticated patient."""
    total, records = get_cvd_assessment_history(
        db=db,
        patient=current_patient,
        limit=limit,
        offset=offset,
    )
    return CvdAssessmentHistoryResponse(
        total=total,
        limit=limit,
        offset=offset,
        assessments=[CvdAssessmentHistoryItem.model_validate(r) for r in records],
    )


@router.get(
    "/{assessment_id}",
    response_model=CvdAssessmentDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a single persisted CVD assessment",
    description=(
        "Retrieves full details of a persisted CVD assessment owned by the authenticated "
        "patient. Returns 404 if the record does not exist or belongs to another patient."
    ),
)
def get_patient_cvd_assessment(
    assessment_id: int,
    current_patient: Patient = Depends(get_current_patient),
    db: Session = Depends(get_db),
) -> CvdAssessmentDetailResponse:
    """Retrieve one persisted CVD assessment belonging to the authenticated patient."""
    assessment = get_cvd_assessment_by_id(
        db=db,
        patient=current_patient,
        assessment_id=assessment_id,
    )
    return CvdAssessmentDetailResponse.model_validate(assessment)
