"""
Integration tests for the frozen 70k CVD ML predictor endpoints.

Tests verify:
- Lifespan initialization and singleton predictor lifecycle.
- Single prediction with valid synthetic inputs.
- Vectorized batch prediction with multiple synthetic inputs.
- Normalization of age inputs (years vs days).
- Graceful median-imputation for null or physiologically anomalous measurements.
- Strict rejection (HTTP 422) for missing fields, out-of-domain categoricals,
  and fractional categoricals.
- Safe HTTP 503 handling when model is unavailable.
- Sanitized HTTP 500 handling on unexpected prediction errors (no path/trace leaks).
- Health and metadata endpoints.
"""

from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.cvd_prediction_service import cvd_prediction_service


@pytest.fixture(scope="module")
def client():
    """TestClient context ensuring FastAPI lifespan events execute."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def synthetic_record():
    """Standard valid synthetic assessment record (age in years)."""
    return {
        "age": 52.0,
        "gender": 1,
        "height": 164.0,
        "weight": 68.0,
        "ap_hi": 120.0,
        "ap_lo": 80.0,
        "cholesterol": 1,
        "gluc": 1,
        "smoke": 0,
        "alco": 0,
        "active": 1,
    }


# ==============================================================================
# 1. HEALTH AND METADATA TESTS
# ==============================================================================


def test_cvd_health_endpoint(client):
    """GET /api/v1/cvd/health returns 200, healthy status, and verified SHA-256."""
    response = client.get("/api/v1/cvd/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["model_name"] == "HistGradientBoostingClassifier"
    assert data["model_version"] == "1.0.0"
    assert data["sha256_verified"] is True
    assert data["model_sha256"] == "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"
    assert data["decision_threshold"] == 0.50


def test_cvd_metadata_endpoint(client):
    """GET /api/v1/cvd/metadata returns 200 and complete model training metadata."""
    response = client.get("/api/v1/cvd/metadata")
    assert response.status_code == 200
    data = response.json()
    assert data["model_name"] == "HistGradientBoostingClassifier"
    assert data["status"] == "frozen_champion"
    assert data["locked_decision_threshold"] == 0.50
    assert "dataset" in data
    assert "input_schema" in data


# ==============================================================================
# 2. SINGLE PREDICTION TESTS
# ==============================================================================


def test_cvd_single_prediction_valid(client, synthetic_record):
    """POST /api/v1/cvd/predict with valid record returns 200 and schema-compliant response."""
    response = client.post("/api/v1/cvd/predict", json=synthetic_record)
    assert response.status_code == 200
    data = response.json()

    assert 0.0 <= data["prediction_probability"] <= 1.0
    assert data["predicted_class"] in (0, 1)
    assert data["threshold"] == 0.50

    # Audit quality flags: clean measurements have no flags set
    flags = data["quality_flags"]
    assert flags["height_invalid"] is False
    assert flags["weight_invalid"] is False
    assert flags["sbp_invalid"] is False
    assert flags["dbp_invalid"] is False
    assert flags["bp_relationship_invalid"] is False
    assert flags["any_measurement_imputed"] is False

    # Processed features snapshot
    feats = data["features_processed"]
    assert feats["age"] == 52.0
    assert feats["gender"] == 1.0
    assert feats["bmi"] is not None
    assert feats["pulse_pressure"] == 40.0
    assert feats["map"] is not None

    # Model metadata and non-diagnostic disclaimer
    meta = data["model_metadata"]
    assert meta["model_name"] == "HistGradientBoostingClassifier"
    assert meta["model_sha256"] == "f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d"
    assert "educational" in data["disclaimer"].lower()


def test_cvd_single_prediction_age_in_days(client, synthetic_record):
    """Record with age in days (> 120) is automatically converted to years."""
    record = dict(synthetic_record)
    record["age"] = 19724.0  # 19724 / 365.25 ≈ 54.0 years

    response = client.post("/api/v1/cvd/predict", json=record)
    assert response.status_code == 200
    data = response.json()
    assert 0.0 <= data["prediction_probability"] <= 1.0
    assert abs(data["features_processed"]["age"] - 54.0) < 0.1


# ==============================================================================
# 3. BATCH PREDICTION TESTS
# ==============================================================================


def test_cvd_batch_prediction_valid(client, synthetic_record):
    """POST /api/v1/cvd/predict/batch returns structured batch results and summary counts."""
    rec2 = dict(synthetic_record)
    rec2["age"] = 62.0
    rec2["cholesterol"] = 3
    rec2["ap_hi"] = 160.0
    rec2["ap_lo"] = 100.0

    payload = {"records": [synthetic_record, rec2]}
    response = client.post("/api/v1/cvd/predict/batch", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["total_records"] == 2
    assert len(data["results"]) == 2
    assert data["class_1_count"] + data["class_0_count"] == 2

    for res in data["results"]:
        assert 0.0 <= res["prediction_probability"] <= 1.0
        assert res["predicted_class"] in (0, 1)
        assert res["threshold"] == 0.50


def test_cvd_batch_prediction_empty_records_returns_422(client):
    """Empty batch records list is rejected with HTTP 422."""
    response = client.post("/api/v1/cvd/predict/batch", json={"records": []})
    assert response.status_code == 422


# ==============================================================================
# 4. MEASUREMENT IMPUTATION & ANOMALY HANDLING
# ==============================================================================


def test_cvd_null_measurements_gracefully_imputed(client, synthetic_record):
    """Null optional measurements do NOT fail; they are median-imputed with audit flags."""
    record = dict(synthetic_record)
    record["height"] = None
    record["weight"] = None
    record["ap_hi"] = None
    record["ap_lo"] = None

    response = client.post("/api/v1/cvd/predict", json=record)
    assert response.status_code == 200
    data = response.json()

    flags = data["quality_flags"]
    assert flags["height_invalid"] is True
    assert flags["weight_invalid"] is True
    assert flags["sbp_invalid"] is True
    assert flags["dbp_invalid"] is True
    assert flags["any_measurement_imputed"] is True


def test_cvd_blood_pressure_inversion_gracefully_handled(client, synthetic_record):
    """ap_hi <= ap_lo anomaly is flagged as unphysiologic and imputed."""
    record = dict(synthetic_record)
    record["ap_hi"] = 110.0
    record["ap_lo"] = 120.0  # Inverted blood pressure

    response = client.post("/api/v1/cvd/predict", json=record)
    assert response.status_code == 200
    data = response.json()

    flags = data["quality_flags"]
    assert flags["bp_relationship_invalid"] is True
    assert flags["any_measurement_imputed"] is True


# ==============================================================================
# 5. INPUT VALIDATION & ERROR REJECTION (HTTP 422)
# ==============================================================================


@pytest.mark.parametrize(
    "missing_field",
    ["age", "gender", "cholesterol", "gluc", "smoke", "alco", "active"],
)
def test_cvd_missing_required_field_returns_422(client, synthetic_record, missing_field):
    """Missing any mandatory demographic or behavioral feature yields HTTP 422."""
    record = dict(synthetic_record)
    del record[missing_field]

    response = client.post("/api/v1/cvd/predict", json=record)
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        ("gender", 3),
        ("gender", 0),
        ("gender", 1.5),
        ("cholesterol", 0),
        ("cholesterol", 4),
        ("cholesterol", 2.5),
        ("gluc", 0),
        ("gluc", 4),
        ("smoke", 2),
        ("smoke", -1),
        ("alco", 2),
        ("active", 2),
        ("age", 15.0),    # Under 18
        ("age", 130.0),   # Over 120 years
    ],
)
def test_cvd_invalid_domain_or_fractional_categorical_returns_422(
    client, synthetic_record, field, invalid_value
):
    """Out-of-domain categoricals and fractional values yield HTTP 422."""
    record = dict(synthetic_record)
    record[field] = invalid_value

    response = client.post("/api/v1/cvd/predict", json=record)
    assert response.status_code == 422


def test_cvd_extra_forbidden_fields_returns_422(client, synthetic_record):
    """Unknown extra attributes yield HTTP 422 due to ConfigDict(extra='forbid')."""
    record = dict(synthetic_record)
    record["unrecognized_feature"] = "malicious_payload"

    response = client.post("/api/v1/cvd/predict", json=record)
    assert response.status_code == 422


# ==============================================================================
# 6. LIFESPAN, SINGLETON, AND RESILIENCE TESTS (HTTP 503 / 500)
# ==============================================================================


def test_cvd_predictor_singleton_lifecycle(client):
    """Predictor is loaded once into app.state and persists across multiple requests."""
    assert hasattr(app.state, "cvd_predictor")
    predictor_instance = app.state.cvd_predictor
    assert predictor_instance is not None
    assert cvd_prediction_service.is_available is True
    # The predictor in cvd_prediction_service must be the exact same instance
    assert cvd_prediction_service.get_predictor() is predictor_instance


def test_cvd_model_unavailable_returns_503(client, synthetic_record):
    """If predictor is marked unavailable, predict returns HTTP 503."""
    with patch.object(cvd_prediction_service, "_predictor", None):
        response = client.post("/api/v1/cvd/predict", json=synthetic_record)
        assert response.status_code == 503
        data = response.json()
        assert "unavailable" in data["detail"].lower()


def test_cvd_batch_model_unavailable_returns_503(client, synthetic_record):
    """If predictor is marked unavailable, batch predict returns HTTP 503."""
    with patch.object(cvd_prediction_service, "_predictor", None):
        response = client.post(
            "/api/v1/cvd/predict/batch",
            json={"records": [synthetic_record]},
        )
        assert response.status_code == 503


def test_cvd_unexpected_prediction_error_returns_500_without_path_leak(
    client, synthetic_record
):
    """Unexpected runtime exceptions return HTTP 500 without leaking stack traces or paths."""
    mock_predictor = MagicMock()
    mock_predictor.predict_record.side_effect = RuntimeError(
        "Critical internal error at /secret/path/to/models/hist_gradient_boosting.joblib"
    )

    with patch.object(cvd_prediction_service, "get_predictor", return_value=mock_predictor):
        response = client.post("/api/v1/cvd/predict", json=synthetic_record)
        assert response.status_code == 500
        detail = response.json()["detail"]
        assert detail == "An unexpected error occurred during prediction."
        assert "/secret/path" not in detail
        assert "Traceback" not in detail
