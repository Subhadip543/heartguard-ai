from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CvdAssessment(Base):
    """Persistent record for an authenticated 70K CVD model prediction."""

    __tablename__ = "cvd_assessments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Validated input features (nullable preserved for optional measurements)
    age: Mapped[float] = mapped_column(Float, nullable=False)
    gender: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    ap_hi: Mapped[float | None] = mapped_column(Float, nullable=True)
    ap_lo: Mapped[float | None] = mapped_column(Float, nullable=True)
    cholesterol: Mapped[int] = mapped_column(Integer, nullable=False)
    gluc: Mapped[int] = mapped_column(Integer, nullable=False)
    smoke: Mapped[int] = mapped_column(Integer, nullable=False)
    alco: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[int] = mapped_column(Integer, nullable=False)

    # Model inference outputs and provenance metadata
    prediction_probability: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_class: Mapped[int] = mapped_column(Integer, nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    model_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    # Preprocessing quality flags and normalized/derived feature snapshot
    quality_flags: Mapped[dict[str, bool]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
    )
    features_processed: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_cvd_assessments_patient_created", "patient_id", "created_at"),
    )
