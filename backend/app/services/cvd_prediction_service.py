"""
CVD Prediction Service.

Integrates the frozen 70k CVD ML pipeline (HistGradientBoosting champion)
from ml_cvd_70k into the backend application.

Ensures singleton predictor lifecycle, safe lifespan initialization,
cryptographic integrity checks, non-diagnostic neutral terminology,
and sanitized error reporting.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

# Ensure ml_cvd_70k/src is in sys.path for importing the inference engine
_SRC_DIR = settings.ML_CVD_DIR / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

try:
    from predict import (
        EXPECTED_CHAMPION_SHA256,
        LOCKED_DECISION_THRESHOLD,
        HeartGuardPredictor,
        ModelIntegrityError,
        ValidationError,
    )
except ImportError as err:
    logger.error("Failed to import HeartGuardPredictor from ml_cvd_70k: %s", err)
    HeartGuardPredictor = None  # type: ignore[assignment, misc]
    ValidationError = ValueError  # type: ignore[assignment, misc]
    ModelIntegrityError = RuntimeError  # type: ignore[assignment, misc]
    EXPECTED_CHAMPION_SHA256 = "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"
    LOCKED_DECISION_THRESHOLD = 0.50


class CvdPredictionService:
    """Singleton service wrapping the frozen 70k CVD model predictor."""

    def __init__(self) -> None:
        self._predictor: Optional[Any] = None
        self._init_error: Optional[str] = None
        self._initialized: bool = False

    def initialize(
        self,
        model_path: Optional[Union[str, Path]] = None,
        verify_hash: bool = True,
    ) -> None:
        """
        Initialize the predictor singleton once at application startup.

        Safe against missing files or hash mismatches: logs errors and marks
        service as unavailable rather than crashing the application.
        """
        if self._initialized and self._predictor is not None:
            logger.info("CvdPredictionService already initialized.")
            return

        target_path = Path(model_path) if model_path else settings.ML_CVD_MODEL_PATH

        if HeartGuardPredictor is None:
            self._init_error = "Inference module failed to import."
            self._initialized = True
            logger.error("CvdPredictionService initialization failed: %s", self._init_error)
            return

        try:
            logger.info("Initializing CvdPredictionService with model: %s", target_path)
            predictor = HeartGuardPredictor(model_path=target_path, verify_hash=verify_hash)
            self._predictor = predictor
            self._init_error = None
            self._initialized = True
            logger.info(
                "CvdPredictionService successfully initialized. SHA-256: %s",
                predictor.model_sha256,
            )
        except (FileNotFoundError, ModelIntegrityError, Exception) as exc:
            self._predictor = None
            self._init_error = str(exc)
            self._initialized = True
            logger.error(
                "CvdPredictionService initialization failed (%s): %s",
                exc.__class__.__name__,
                exc,
            )

    @property
    def is_available(self) -> bool:
        """Check if predictor is initialized and ready to serve predictions."""
        return self._initialized and self._predictor is not None and self._init_error is None

    def get_predictor(self) -> Any:
        """
        Get the active predictor instance.

        Raises:
            HTTPException: 503 if the predictor is uninitialized or unavailable.
        """
        if not self.is_available:
            detail = "CVD prediction model is currently unavailable."
            if self._init_error:
                logger.warning("Predictor accessed while in error state: %s", self._init_error)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=detail,
            )
        return self._predictor

    def predict_single(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute prediction for a single assessment record.

        Raises:
            HTTPException 422: If record validation fails.
            HTTPException 503: If predictor is unavailable.
            HTTPException 500: If unexpected runtime error occurs.
        """
        predictor = self.get_predictor()

        try:
            result = predictor.predict_record(record)
            return result
        except ValidationError as err:
            logger.warning("CVD prediction record validation failed: %s", err)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(err),
            ) from err
        except Exception as exc:
            logger.exception("Unexpected error during CVD single prediction.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred during prediction.",
            ) from exc

    def predict_batch(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Execute batch prediction for a list of assessment records.

        Raises:
            HTTPException 422: If any record validation fails.
            HTTPException 503: If predictor is unavailable.
            HTTPException 500: If unexpected runtime error occurs.
        """
        predictor = self.get_predictor()

        if not records:
            return {
                "results": [],
                "total_records": 0,
                "class_1_count": 0,
                "class_0_count": 0,
            }

        try:
            results = predictor.predict_batch(records)
            class_1_count = sum(1 for r in results if r["predicted_class"] == 1)
            class_0_count = len(results) - class_1_count
            return {
                "results": results,
                "total_records": len(results),
                "class_1_count": class_1_count,
                "class_0_count": class_0_count,
            }
        except ValidationError as err:
            logger.warning("CVD batch prediction validation failed: %s", err)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(err),
            ) from err
        except Exception as exc:
            logger.exception("Unexpected error during CVD batch prediction.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred during batch prediction.",
            ) from exc

    def get_health(self) -> Dict[str, Any]:
        """Return health status and integrity verification info."""
        if not self.is_available:
            return {
                "status": "unavailable",
                "model_name": "HistGradientBoostingClassifier",
                "model_version": "1.0.0",
                "model_sha256": "unknown",
                "sha256_verified": False,
                "decision_threshold": LOCKED_DECISION_THRESHOLD,
                "framework": "scikit-learn 1.9.1",
            }

        predictor = self._predictor
        sha256 = predictor.model_sha256 if predictor else ""
        sha256_verified = sha256 == EXPECTED_CHAMPION_SHA256

        return {
            "status": "healthy" if sha256_verified else "degraded",
            "model_name": "HistGradientBoostingClassifier",
            "model_version": "1.0.0",
            "model_sha256": sha256,
            "sha256_verified": sha256_verified,
            "decision_threshold": LOCKED_DECISION_THRESHOLD,
            "framework": "scikit-learn 1.9.1",
        }

    def get_metadata(self) -> Dict[str, Any]:
        """Return the complete model metadata JSON."""
        metadata_path = settings.ML_CVD_DIR / "models" / "model_metadata.json"
        if not metadata_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Model metadata artifact not found.",
            )
        try:
            with open(metadata_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.error("Failed to load model metadata: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to read model metadata.",
            ) from exc


# Global singleton instance
cvd_prediction_service = CvdPredictionService()
