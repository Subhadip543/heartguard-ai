"""
Integration tests for authenticated 70K CVD assessment persistence and history.

Uses an isolated in-memory SQLite database and synthetic assessment inputs only.
Never accesses production databases, Gemini APIs, or the held-out ML test partition.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Assessment, CvdAssessment, PasswordResetToken, Patient  # noqa: F401
from app.services.cvd_prediction_service import cvd_prediction_service


@pytest.fixture
def client_and_session():
    """Isolated SQLite database + TestClient with lifespan initialization."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture
def synthetic_cvd_record():
    """Standard valid synthetic input matching CvdAssessmentRequest."""
    return {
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
    }


def _register_and_login(client: TestClient, name: str, email: str, phone: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "phone": phone,
            "password": "TestPassword@123",
        },
    )
    assert reg.status_code in (200, 201)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "TestPassword@123"},
    )
    assert login.status_code == 200
    return login.json()["token"]


# ==============================================================================
# 1. AUTHENTICATION & AUTHORIZATION
# ==============================================================================


def test_unauthenticated_requests_return_401(client_and_session, synthetic_cvd_record):
    """Creating, listing, and fetching persisted CVD assessments require authentication."""
    client, _ = client_and_session

    post_resp = client.post("/api/v1/cvd/assessments", json=synthetic_cvd_record)
    assert post_resp.status_code == 401

    list_resp = client.get("/api/v1/cvd/assessments")
    assert list_resp.status_code == 401

    detail_resp = client.get("/api/v1/cvd/assessments/1")
    assert detail_resp.status_code == 401


# ==============================================================================
# 2. PERSISTENCE & PREDICTION PARITY
# ==============================================================================


def test_authenticated_creation_persists_and_matches_prediction(
    client_and_session, synthetic_cvd_record
):
    """
    Authenticated POST persists inputs, model metadata, flags, and exact outputs
    matching stateless POST /api/v1/cvd/predict.
    """
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "Alice Patient", "alice@example.com", "9876543210")

    stateless_resp = client.post("/api/v1/cvd/predict", json=synthetic_cvd_record)
    assert stateless_resp.status_code == 200
    stateless_data = stateless_resp.json()

    resp = client.post(
        "/api/v1/cvd/assessments",
        json=synthetic_cvd_record,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    saved_data = resp.json()

    assert saved_data["id"] > 0
    assert saved_data["patient_id"] > 0
    assert saved_data["prediction_probability"] == stateless_data["prediction_probability"]
    assert saved_data["predicted_class"] == stateless_data["predicted_class"]
    assert saved_data["threshold"] == 0.50
    assert saved_data["model_name"] == stateless_data["model_metadata"]["model_name"]
    assert saved_data["model_version"] == stateless_data["model_metadata"]["model_version"]
    assert saved_data["model_sha256"] == stateless_data["model_metadata"]["model_sha256"]
    assert saved_data["quality_flags"] == stateless_data["quality_flags"]
    assert saved_data["features_processed"] == stateless_data["features_processed"]
    assert "educational" in saved_data["disclaimer"].lower()
    assert "diagnosis" not in saved_data["disclaimer"].lower() or "not intended for clinical diagnosis" in saved_data["disclaimer"].lower()
    assert saved_data["created_at"] is not None

    with SessionLocal() as db:
        row = db.scalar(select(CvdAssessment).where(CvdAssessment.id == saved_data["id"]))
        assert row is not None
        assert row.patient_id == saved_data["patient_id"]
        assert row.prediction_probability == saved_data["prediction_probability"]
        assert row.predicted_class == saved_data["predicted_class"]
        assert row.age == synthetic_cvd_record["age"]
        assert row.height == synthetic_cvd_record["height"]


def test_authenticated_creation_nullable_measurements_preserved(
    client_and_session, synthetic_cvd_record
):
    """Nullable physical measurements persist as None and record imputation flags."""
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "Null Meas", "nullmeas@example.com", "9876543211")

    record = {**synthetic_cvd_record, "height": None, "weight": None, "ap_hi": None, "ap_lo": None}
    resp = client.post(
        "/api/v1/cvd/assessments",
        json=record,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()

    assert data["height"] is None
    assert data["weight"] is None
    assert data["ap_hi"] is None
    assert data["ap_lo"] is None
    assert data["quality_flags"]["any_measurement_imputed"] is True
    assert data["quality_flags"]["height_invalid"] is True

    with SessionLocal() as db:
        row = db.scalar(select(CvdAssessment).where(CvdAssessment.id == data["id"]))
        assert row is not None
        assert row.height is None
        assert row.weight is None


def test_invalid_payload_does_not_persist_record(client_and_session, synthetic_cvd_record):
    """Schema validation failures return 422 and do not insert rows."""
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "Bad Input", "bad@example.com", "9876543212")

    bad_record = {**synthetic_cvd_record, "gender": 1.5}
    resp = client.post(
        "/api/v1/cvd/assessments",
        json=bad_record,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422

    with SessionLocal() as db:
        rows = db.scalars(select(CvdAssessment)).all()
        assert rows == []


# ==============================================================================
# 3. HISTORY, ORDERING, PAGINATION & OWNERSHIP ISOLATION
# ==============================================================================


def test_history_patient_isolation_and_no_raw_inputs(
    client_and_session, synthetic_cvd_record
):
    """
    History endpoint returns only the authenticated patient's records and omits
    raw health input parameters from summary items.
    """
    client, _ = client_and_session
    token_a = _register_and_login(client, "Patient A", "a@example.com", "9876543213")
    token_b = _register_and_login(client, "Patient B", "b@example.com", "9876543214")

    r_a = client.post(
        "/api/v1/cvd/assessments",
        json=synthetic_cvd_record,
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r_a.status_code == 201

    hist_b = client.get(
        "/api/v1/cvd/assessments",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert hist_b.status_code == 200
    assert hist_b.json()["total"] == 0
    assert hist_b.json()["assessments"] == []

    hist_a = client.get(
        "/api/v1/cvd/assessments",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert hist_a.status_code == 200
    data_a = hist_a.json()
    assert data_a["total"] == 1
    assert len(data_a["assessments"]) == 1

    item = data_a["assessments"][0]
    expected_keys = {
        "id",
        "created_at",
        "prediction_probability",
        "predicted_class",
        "threshold",
        "model_name",
        "model_version",
        "model_sha256",
        "quality_flags",
    }
    assert set(item.keys()) == expected_keys
    for raw_field in ("age", "gender", "height", "weight", "ap_hi", "ap_lo", "cholesterol", "gluc", "smoke", "alco", "active", "patient_id"):
        assert raw_field not in item


def test_history_newest_first_ordering_and_pagination(
    client_and_session, synthetic_cvd_record
):
    """History sorts by created_at DESC, id DESC and honors limit/offset pagination."""
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "Pager", "pager@example.com", "9876543215")

    created_ids = []
    for age_val in (40.0, 50.0, 60.0):
        resp = client.post(
            "/api/v1/cvd/assessments",
            json={**synthetic_cvd_record, "age": age_val},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201
        created_ids.append(resp.json()["id"])

    # Assign distinct timestamps explicitly so ordering tests both created_at and id
    base_time = datetime(2026, 11, 24, 12, 0, 0, tzinfo=timezone.utc)
    with SessionLocal() as db:
        rows = db.scalars(select(CvdAssessment).order_by(CvdAssessment.id.asc())).all()
        for idx, row in enumerate(rows):
            row.created_at = base_time + timedelta(minutes=idx * 5)
        db.commit()

    page1 = client.get(
        "/api/v1/cvd/assessments?limit=2&offset=0",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert page1.status_code == 200
    d1 = page1.json()
    assert d1["total"] == 3
    assert d1["limit"] == 2
    assert d1["offset"] == 0
    assert [item["id"] for item in d1["assessments"]] == [created_ids[2], created_ids[1]]

    page2 = client.get(
        "/api/v1/cvd/assessments?limit=2&offset=2",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert page2.status_code == 200
    d2 = page2.json()
    assert d2["total"] == 3
    assert [item["id"] for item in d2["assessments"]] == [created_ids[0]]


def test_invalid_pagination_returns_422(client_and_session):
    """Invalid limit or offset query parameters are rejected with HTTP 422."""
    client, _ = client_and_session
    token = _register_and_login(client, "PagVal", "pagval@example.com", "9876543216")
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/cvd/assessments?limit=0", headers=headers).status_code == 422
    assert client.get("/api/v1/cvd/assessments?limit=101", headers=headers).status_code == 422
    assert client.get("/api/v1/cvd/assessments?offset=-1", headers=headers).status_code == 422


# ==============================================================================
# 4. INDIVIDUAL RETRIEVAL & OWNERSHIP PROTECTION
# ==============================================================================


def test_individual_retrieval_own_and_foreign_and_missing(
    client_and_session, synthetic_cvd_record
):
    """
    Owner can retrieve assessment detail; another patient or nonexistent ID
    receives uniform HTTP 404 without leaking record existence.
    """
    client, _ = client_and_session
    token_owner = _register_and_login(client, "Owner", "owner@example.com", "9876543217")
    token_other = _register_and_login(client, "Other", "other@example.com", "9876543218")

    create_resp = client.post(
        "/api/v1/cvd/assessments",
        json=synthetic_cvd_record,
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert create_resp.status_code == 201
    assessment_id = create_resp.json()["id"]

    # Owner gets 200 with full details
    owner_resp = client.get(
        f"/api/v1/cvd/assessments/{assessment_id}",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert owner_resp.status_code == 200
    detail = owner_resp.json()
    assert detail["id"] == assessment_id
    assert detail["age"] == synthetic_cvd_record["age"]
    assert detail["features_processed"] is not None
    assert "disclaimer" in detail

    # Foreign patient gets 404 (not 403)
    foreign_resp = client.get(
        f"/api/v1/cvd/assessments/{assessment_id}",
        headers={"Authorization": f"Bearer {token_other}"},
    )
    assert foreign_resp.status_code == 404
    assert foreign_resp.json()["detail"] == "Assessment not found."

    # Nonexistent record gets identical 404
    missing_resp = client.get(
        "/api/v1/cvd/assessments/999999",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert missing_resp.status_code == 404
    assert missing_resp.json()["detail"] == "Assessment not found."


# ==============================================================================
# 5. FAILURE & TRANSACTION SAFETY
# ==============================================================================


def test_model_unavailable_returns_503_and_does_not_write_db(
    client_and_session, synthetic_cvd_record
):
    """If the ML predictor is unavailable, endpoint returns 503 and writes nothing."""
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "ModelDown", "down@example.com", "9876543219")

    with patch.object(cvd_prediction_service, "_predictor", None):
        resp = client.post(
            "/api/v1/cvd/assessments",
            json=synthetic_cvd_record,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 503

    with SessionLocal() as db:
        rows = db.scalars(select(CvdAssessment)).all()
        assert rows == []


def test_database_commit_failure_rolls_back_and_returns_sanitized_500(
    client_and_session, synthetic_cvd_record
):
    """
    Simulated DB commit failure rolls back the transaction, persists no rows,
    and returns sanitized HTTP 500 without leaking SQL or internal paths.
    """
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "DbFail", "dbfail@example.com", "9876543220")

    from sqlalchemy.orm import Session as SaSession

    rollback_called = False
    original_rollback = SaSession.rollback

    def tracking_rollback(self):
        nonlocal rollback_called
        rollback_called = True
        return original_rollback(self)

    with (
        patch.object(
            SaSession,
            "commit",
            side_effect=SQLAlchemyError("FATAL SQL INSERT INTO cvd_assessments /secret/db"),
        ),
        patch.object(SaSession, "rollback", tracking_rollback),
    ):
        resp = client.post(
            "/api/v1/cvd/assessments",
            json=synthetic_cvd_record,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 500
        detail = resp.json()["detail"]
        assert detail == "Unable to create and save CVD assessment."
        assert "SQL" not in detail
        assert "/secret" not in detail
        assert rollback_called is True

    with SessionLocal() as db:
        rows = db.scalars(select(CvdAssessment)).all()
        assert rows == []


def test_legacy_cleveland_assessments_coexist_independently(
    client_and_session, synthetic_cvd_record, monkeypatch
):
    """Legacy Cleveland assessments and new CVD assessments remain cleanly isolated."""
    client, SessionLocal = client_and_session
    token = _register_and_login(client, "Coexist", "coexist@example.com", "9876543221")
    headers = {"Authorization": f"Bearer {token}"}

    # Mock legacy Cleveland predictor to keep test isolated from legacy joblib file
    from app.api.v1.endpoints import assessments as legacy_assessments

    monkeypatch.setattr(
        legacy_assessments,
        "get_prediction",
        lambda patient_data, threshold=0.5: {
            "prediction": 0,
            "prediction_label": "No heart disease detected",
            "positive_probability": 0.15,
            "threshold": threshold,
            "model_name": "Random Forest",
        },
    )

    legacy_payload = {
        "patient": {
            "age": 55,
            "sex": 1,
            "cp": 4,
            "trestbps": 140,
            "chol": 240,
            "fbs": 0,
            "restecg": 0,
            "thalach": 150,
            "exang": 0,
            "oldpeak": 1.0,
            "slope": 2,
            "ca": 0,
            "thal": 3,
        }
    }

    r_legacy = client.post("/api/v1/assessments", json=legacy_payload, headers=headers)
    assert r_legacy.status_code == 201

    r_cvd = client.post("/api/v1/cvd/assessments", json=synthetic_cvd_record, headers=headers)
    assert r_cvd.status_code == 201

    assert client.get("/api/v1/assessments", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/cvd/assessments", headers=headers).json()["total"] == 1

    with SessionLocal() as db:
        assert len(db.scalars(select(Assessment)).all()) == 1
        assert len(db.scalars(select(CvdAssessment)).all()) == 1
