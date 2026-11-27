-- HeartGuard AI Database Migration
-- 003_create_cvd_assessments.sql
-- Description: Creates cvd_assessments table and indexes for persistent 70K CVD model assessments.
-- Note: Safe, idempotent migration. Does not alter existing tables.

CREATE TABLE IF NOT EXISTS cvd_assessments (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    age DOUBLE PRECISION NOT NULL,
    gender INTEGER NOT NULL,
    height DOUBLE PRECISION,
    weight DOUBLE PRECISION,
    ap_hi DOUBLE PRECISION,
    ap_lo DOUBLE PRECISION,
    cholesterol INTEGER NOT NULL,
    gluc INTEGER NOT NULL,
    smoke INTEGER NOT NULL,
    alco INTEGER NOT NULL,
    active INTEGER NOT NULL,
    prediction_probability DOUBLE PRECISION NOT NULL,
    predicted_class INTEGER NOT NULL,
    threshold DOUBLE PRECISION NOT NULL,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    model_sha256 VARCHAR(64) NOT NULL,
    quality_flags JSONB NOT NULL,
    features_processed JSONB,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_cvd_assessments_id ON cvd_assessments(id);
CREATE INDEX IF NOT EXISTS ix_cvd_assessments_patient_id ON cvd_assessments(patient_id);
CREATE INDEX IF NOT EXISTS ix_cvd_assessments_patient_created ON cvd_assessments(patient_id, created_at);
