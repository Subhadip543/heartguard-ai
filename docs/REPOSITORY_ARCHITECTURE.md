# HeartGuard AI — Complete Repository Architecture & Technical Audit

**Audit Date:** 2026-11-30  
**Repository:** `heartguard-ai` (Git HEAD: `c11fd97`, branch `main`)  
**Scope:** Read-only deep inspection of Frontend, Backend, Database, ML (`ml_cvd_70k/` & legacy `ml/`), Deployment, Testing, and Code Quality.

---

## 1. Project Overview

**HeartGuard AI** is a full-stack cardiovascular disease (CVD) risk-screening and patient health management web application. It combines:
- A **React 19 + Vite 8** Single-Page Application (SPA) with dark/light theming, multilingual support (English, Hindi, Bengali), an 11-feature CVD screening form, longitudinal risk trend charts, client-side PDF report generation, an interactive anatomical heart explorer, a Leaflet/OpenStreetMap emergency hospital locator, and a Gemini-backed educational AI assistant.
- A **FastAPI 0.162.2 + SQLAlchemy 2.1.8 + PostgreSQL** backend providing Argon2id + HS256 JWT authentication, password recovery, patient profile management, assessment persistence, and Gemini AI proxying.
- A **dual ML inference architecture**:
  1. **Active 70K CVD Pipeline (`ml_cvd_70k/`)**: A frozen `HistGradientBoostingClassifier` (`v1.0.0`, `410 KB`, SHA-256 verified) trained on 70,000 Kaggle cardiovascular records, loaded once at FastAPI lifespan startup and served via `/api/v1/cvd/*`.
  2. **Legacy UCI Pipeline (`ml/`)**: A 13-feature `RandomForestClassifier` trained on 918 multi-site UCI records, lazy-loaded via `/api/v1/predict` and `/api/v1/assessments`.

> [!NOTE]
> All predictions are non-diagnostic research/screening outputs (`threshold = 0.50` for the 70K CVD model) and include a clinical disclaimer.

---

## 2. Complete Directory Tree

```text
heartguard-ai/
├── .env.example
├── .gitignore
├── .python-version
├── HeartGuard-Frontend-Source.zip
├── HeartGuard_AI_Project_Documentation.docx
├── HeartGuard_AI_Project_Documentation.pdf
├── README.md
├── design.md
├── runtime.txt
├── .github/
│   ├── .gitkeep
│   ├── pull_request_template.md
│   └── ISSUE_TEMPLATE/
│       └── bug_report.md
├── backend/
│   ├── .python-version
│   ├── README.md
│   ├── requirements-dev.txt
│   ├── requirements.txt
│   ├── runtime.txt
│   ├── docs/
│   │   └── CVD_PREDICTOR_INTEGRATION.md
│   ├── migrations/
│   │   ├── 001_create_password_reset_tokens.sql
│   │   ├── 002_add_patient_optional_profile_fields.sql
│   │   └── 003_create_cvd_assessments.sql
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── router.py
│   │   │       └── endpoints/
│   │   │           ├── __init__.py
│   │   │           ├── ai.py
│   │   │           ├── assessments.py
│   │   │           ├── auth.py
│   │   │           ├── cvd_assessments.py
│   │   │           ├── cvd_predict.py
│   │   │           ├── health.py
│   │   │           ├── patients.py
│   │   │           └── predict.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── dependencies.py
│   │   │   └── security.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── init_db.py
│   │   │   └── session.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── assessment.py
│   │   │   ├── cvd_assessment.py
│   │   │   ├── password_reset.py
│   │   │   └── patient.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── ai.py
│   │   │   ├── assessment.py
│   │   │   ├── auth.py
│   │   │   ├── cvd_prediction.py
│   │   │   ├── patient.py
│   │   │   └── prediction.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── ai_service.py
│   │   │   ├── cvd_assessment_service.py
│   │   │   ├── cvd_prediction_service.py
│   │   │   ├── email_service.py
│   │   │   └── prediction_service.py
│   │   └── utils/
│   │       └── __init__.py
│   ├── backend/                        # [LEGACY UNUSED DUPLICATE]
│   │   └── app/
│   │       ├── api/v1/{router.py, endpoints/auth.py}
│   │       ├── core/security.py
│   │       └── schemas/auth.py
│   └── tests/
│       ├── unit/.gitkeep
│       └── integration/
│           ├── .gitkeep
│           ├── test_ai.py
│           ├── test_api.py
│           ├── test_cvd_assessments.py
│           ├── test_cvd_predict.py
│           ├── test_password_recovery.py
│           └── test_patient_features.py
├── frontend/
│   ├── README.md
│   ├── eslint.config.js
│   ├── index.html
│   ├── package-lock.json
│   ├── package.json
│   ├── vercel.json
│   ├── vite.config.js
│   ├── public/
│   │   ├── favicon.svg
│   │   ├── heart.jpg
│   │   ├── heart.png.png
│   │   ├── icons.svg
│   │   └── images/heart.png
│   └── src/
│       ├── App.css                     # [UNUSED]
│       ├── App.jsx
│       ├── DashboardSidebar.{jsx,css}
│       ├── DoctorDashboard.{jsx,css}
│       ├── Emergency.{jsx,css}
│       ├── FindDoctors.{jsx,css}
│       ├── GeminiTest.jsx              # [LEGACY]
│       ├── HeartAssistant.{jsx,css}
│       ├── HeartResources.{jsx,css}
│       ├── SettingsPanel.{jsx,css}
│       ├── ThemeToggle.jsx             # [UNUSED SHIM]
│       ├── animation.css
│       ├── index.css
│       ├── main.jsx
│       ├── theme.css
│       ├── api/
│       │   ├── authSession.js
│       │   ├── backendHealth.js
│       │   └── cvdClient.js
│       ├── assets/                     # [UNUSED] hero.png, react.svg, vite.svg
│       ├── components/
│       │   ├── BackendAuthBanner.jsx
│       │   ├── BackendConnectionNotice.{jsx,css}
│       │   ├── BrandMark.jsx
│       │   ├── MobileAppShell.{jsx,css}
│       │   ├── ProbabilityTrendChart.{jsx,css}
│       │   ├── ProtectedRoute.jsx
│       │   └── ui/
│       │       ├── index.js, ui.css
│       │       ├── Alert.jsx, Badge.jsx, Button.jsx, EmptyState.jsx, Input.jsx, Skeleton.jsx
│       │       ├── SelectControl.{jsx,css}, ViewMoreControl.{jsx,css}
│       │       └── Card.jsx, PageHeader.jsx, Select.jsx  # [UNUSED EXPORTS]
│       ├── context/
│       │   ├── ThemeContext.jsx, ThemeProvider.jsx, ThemeToggle.jsx
│       │   ├── useAuth.js, useBackendHealth.js, useTheme.js
│       ├── Pages/
│       │   ├── Assessment.css, AssessmentResult.jsx
│       │   ├── Auth.css, AuthLayout.jsx
│       │   ├── Dashboard.jsx           # [UNUSED STUB]
│       │   ├── ForgotPassword.{jsx,css} # [CSS UNUSED]
│       │   ├── HealthAwareness.{jsx,css}
│       │   ├── HeartAssessment.{jsx,css}, HeartAssessment.backup.jsx # [BACKUP]
│       │   ├── HeartExplorer.{jsx,css}
│       │   ├── History.{jsx,css}
│       │   ├── Home.{jsx,css}
│       │   ├── LiveHealthMonitoring.{jsx,css}
│       │   ├── Login.{jsx,css}         # [CSS UNUSED]
│       │   ├── PDashboard.{jsx,css}
│       │   ├── Profile.{jsx,css}
│       │   ├── Registration.{jsx,css}  # [CSS UNUSED]
│       │   └── ResetPassword.jsx
│       └── utils/
│           ├── generateMedicalPdf.js
│           ├── gsapAnimations.js
│           ├── ripple.js
│           ├── usePageMeta.js
│           └── useProgressiveList.js
├── ml/                                 # [LEGACY UCI 918-RECORD PIPELINE]
│   ├── README.md, requirements.txt
│   ├── data/, docs/, models/, notebooks/, reports/, scripts/, src/, tests/
├── ml_cvd_70k/                         # [ACTIVE 70K CVD PIPELINE]
│   ├── README.md, requirements.txt
│   ├── data/
│   │   ├── raw/cardio_train.csv
│   │   └── processed/{split_indices.joblib, split_metadata.json}
│   ├── docs/
│   │   ├── FASTAPI_INTEGRATION_CONTRACT.md
│   │   ├── METHODOLOGY.md
│   │   ├── MODEL_CARD.md
│   │   ├── PROJECT_STRUCTURE.md
│   │   └── TESTING.md
│   ├── models/
│   │   ├── MODEL_CARD.md
│   │   ├── model_metadata.json
│   │   ├── hist_gradient_boosting.joblib                 # [FROZEN CHAMPION]
│   │   ├── experimental_hist_gradient_boosting_calibrated_{isotonic,sigmoid}.joblib
│   │   ├── logistic_regression_{baseline,tuned}.joblib
│   │   └── random_forest_{baseline,tuned}.joblib
│   ├── notebooks/exploration.ipynb
│   ├── reports/                        # Batch 1-3D metrics, SHAP/PDP/calibration/robustness plots
│   ├── src/                            # 20 Python modules (data_validation, preprocessing, feature_engineering, train, tune, calibrate, explain, predict, etc.)
│   └── tests/                          # 9 pytest modules (219 collected tests)
├── docs/                               # Empty .gitkeep subdirs (until this audit)
├── scripts/.gitkeep                    # Empty placeholder
└── tests/{e2e,integration}/.gitkeep    # Empty placeholders
```

*(Ignored/generated directories present on disk: `.git/`, `.pytest_cache/`, `backend/.pytest_cache/`, `backend/.env`, `frontend/node_modules/`, `frontend/dist/`, `.venv/`, `__pycache__/`.)*

---

## 3. Frontend Architecture (`frontend/`)

- **Framework & Build:** React `19.3.1`, React Router DOM `7.18.5`, Vite `8.3.6` (`@vitejs/plugin-react` `6.1.2`), ESLint `10.14.0`.
- **Entry & Shell:** `src/main.jsx` mounts `<App />` (`src/App.jsx`), which wraps `<BrowserRouter>` → `<ThemeProvider>` and renders `<RouteMetaObserver />`, `<MobileAppShell />`, `<BackendConnectionNotice />`, `<ThemeToggle />`, `<SettingsPanel />`, and `<Suspense>`-wrapped lazy routes.
- **Styling:** Hybrid custom-property design system (`src/theme.css`, `src/animation.css`, `src/components/ui/ui.css`) plus co-located page CSS. Tailwind CSS `4.3.4` (`@tailwindcss/vite`) is installed in `package.json` and `vite.config.js`, but `@import "tailwindcss";` is intentionally deferred in `src/index.css` to avoid Preflight conflicts with legacy unlayered CSS.
- **Auth & Session (`src/api/authSession.js`, `src/context/useAuth.js`, `src/components/ProtectedRoute.jsx`):**
  - JWT stored in `sessionStorage` (`heartcareToken`, `heartcarePatient`), checked for `exp` claim client-side, and synchronized via `useSyncExternalStore` + `heartguard-auth-changed` events.
  - `ProtectedRoute` guards `/dashboard`, `/history`, `/profile`, `/heart-resources`, `/live-health`, `/find-doctors`.
  - `PublicOnlyAuthRoute` guards `/login`, `/register`.
  - **Gap:** `/doctor-dashboard` is unguarded.
- **API & Cold-Start Handling (`src/api/backendHealth.js`, `src/api/cvdClient.js`):**
  - `resolveApiUrl()` prefixes `VITE_API_BASE_URL` if set, otherwise uses relative `/api/...` (proxied by Vite in dev, Vercel in prod).
  - `startBackendWakeup()` probes `GET /api/v1/health` with exponential backoff up to `90s` for Render cold starts.
  - `requestJson()` attaches `Bearer` tokens, enforces `60s` timeout, retries `GET`/`HEAD` once on `502`/`503`/`504`, never retries `POST`/`PATCH`, and clears session on `401` (with race-condition token check).

---

## 4. Backend Architecture (`backend/`)

- **Framework & Runtime:** FastAPI `0.162.2` on Python `3.13.7`, Uvicorn `0.54.0`, Pydantic v2 (`pydantic-settings 2.16.2`).
- **Entrypoint (`app/main.py`):**
  - Configures CORS (`settings.FRONTEND_URL` + localhost/127.0.0.1 ports `5173`, `3000`).
  - Mounts `api_router` at `/api/v1`.
  - `lifespan`: runs inline PostgreSQL `ALTER TABLE patients ADD COLUMN IF NOT EXISTS ...` for 9 optional columns, then initializes `cvd_prediction_service` singleton (`app.state.cvd_predictor`).

### API Inventory (`/api/v1`)

| Method | Endpoint | Router | Purpose | Auth |
|---|---|---|---|---|
| `GET` | `/api/v1/health` | `health.py` | Service liveness probe | No |
| `POST` | `/api/v1/auth/register` | `auth.py` | Register patient (`201`) | No |
| `POST` | `/api/v1/auth/login` | `auth.py` | Authenticate & issue HS256 JWT (`30m` TTL) | No |
| `GET` | `/api/v1/auth/me` | `auth.py` | Basic patient identity (4 fields) | JWT |
| `POST` | `/api/v1/auth/forgot-password` | `auth.py` | Generate reset token (`15m` TTL), email/log link | No |
| `POST` | `/api/v1/auth/reset-password` | `auth.py` | Verify SHA-256 token & update Argon2 password | No |
| `GET` | `/api/v1/patients/me` | `patients.py` | Full patient profile (14 fields) | JWT |
| `PATCH` | `/api/v1/patients/me` | `patients.py` | Partial patient profile update | JWT |
| `POST` | `/api/v1/predict` | `predict.py` | Stateless legacy UCI 13-feature prediction | No |
| `POST` | `/api/v1/assessments` | `assessments.py` | Legacy UCI prediction + DB save | JWT |
| `GET` | `/api/v1/assessments` | `assessments.py` | Paginated legacy assessment history | JWT |
| `GET` | `/api/v1/assessments/{id}` | `assessments.py` | Single owned legacy assessment | JWT |
| `POST` | `/api/v1/cvd/predict` | `cvd_predict.py` | Stateless 70K CVD single prediction | No |
| `POST` | `/api/v1/cvd/predict/batch` | `cvd_predict.py` | Stateless 70K CVD batch prediction (1–500) | No |
| `GET` | `/api/v1/cvd/health` | `cvd_predict.py` | 70K CVD model availability & SHA-256 status | No |
| `GET` | `/api/v1/cvd/metadata` | `cvd_predict.py` | Return `ml_cvd_70k/models/model_metadata.json` | No |
| `POST` | `/api/v1/cvd/assessments` | `cvd_assessments.py` | Authenticated 70K CVD prediction + DB save | JWT |
| `GET` | `/api/v1/cvd/assessments` | `cvd_assessments.py` | Paginated 70K CVD history (excludes raw inputs) | JWT |
| `GET` | `/api/v1/cvd/assessments/{id}` | `cvd_assessments.py` | Single owned 70K CVD assessment | JWT |
| `POST` | `/api/v1/ai/chat` | `ai.py` | Educational Gemini AI chat (`httpx` async) | No |

---

## 5. Database Architecture

- **Engine & ORM:** PostgreSQL via `psycopg[binary] 3.3.9`, SQLAlchemy `2.1.8` synchronous `DeclarativeBase` (`pool_pre_ping=True`). No Alembic; uses `app/db/init_db.py` (`create_all`) + 3 raw SQL scripts in `backend/migrations/`.
- **Tables:**
  1. `patients`: `id` (PK), `name`, `email` (UNIQUE, indexed), `phone`, `hashed_password`, `created_at`, plus 9 nullable profile/medical columns (`blood_group`, `height`, `weight`, `medical_conditions`, `allergies`, `medications`, `emergency_contact`, `city`, `address`).
  2. `assessments` (Legacy UCI): `id` (PK), `patient_id` (FK → `patients.id` CASCADE), 13 nullable UCI feature columns, `prediction`, `prediction_label`, `positive_probability`, `threshold`, `model_name`, `created_at`.
  3. `cvd_assessments` (70K CVD): `id` (PK), `patient_id` (FK → `patients.id` CASCADE), 11 CVD input columns (`height`, `weight`, `ap_hi`, `ap_lo` nullable), `prediction_probability`, `predicted_class`, `threshold`, `model_name`, `model_version`, `model_sha256`, `quality_flags` (`JSONB`/`JSON`), `features_processed` (`JSONB`/`JSON`), `created_at`.
  4. `password_reset_tokens`: `id` (PK), `patient_id` (FK → `patients.id` CASCADE), `token_hash` (indexed), `expires_at`, `is_used`, `created_at`.

---

## 6. Machine Learning Architecture (`ml_cvd_70k/` vs. `ml/`)

- **Active 70K CVD Pipeline (`ml_cvd_70k/`):**
  - **Dataset:** `data/raw/cardio_train.csv` (70,000 rows, 11 raw features + `id` + binary `cardio`).
  - **Splitting:** Stratified 70/15/15 (`49,000` train / `10,500` val / `10,500` test, `random_state=42`). Test set quarantined via row-selective CSV loading.
  - **Cleaning & Feature Engineering:** Zero row deletion. `age` converted from days to years (`/ 365.25`). Out-of-bounds `height` (`[120,220]`), `weight` (`[30,250]`), `ap_hi` (`[70,250]`), `ap_lo` (`[40,150]`), and `ap_hi <= ap_lo` are masked to `NaN` and median-imputed. Derives `bmi`, `pulse_pressure`, and `map` (14 features total).
  - **Champion Model:** `HistGradientBoostingClassifier` (`hist_gradient_boosting.joblib`, `410 KB`, SHA-256 `f7aafc5f570dd44a83c34a30157f39f5b68018c4dc2a1d45f11596d6f9d18c2d`), `locked_decision_threshold = 0.50`.
  - **Metrics:** Validation ROC-AUC `0.79721`, Held-Out Test ROC-AUC `0.79288` (`95% CI [0.78421, 0.80157]`), Test Acc `72.77%`, Test Brier `0.18435`.
  - **SHAP & Explainability:** `shap.TreeExplainer`, permutation importance, and PDP (`age`, `cholesterol`) are **offline-only** (`ml_cvd_70k/src/explain.py`). They are **not** integrated into `predict.py` or FastAPI endpoints.
- **Legacy UCI Pipeline (`ml/`):**
  - 918 deduplicated UCI records, 13 features, `RandomForestClassifier` (`ml/models/heartguard_final_pipeline.joblib`), lazy-loaded via `@lru_cache(maxsize=1)`.

---

## 7. Master Architecture Diagrams

### 7.1 System & Deployment Architecture
```mermaid
flowchart LR
    User["Browser (React 19 SPA)"] -->|"HTTPS / SPA"| Vercel["Vercel (frontend/vercel.json)"]
    Vercel -->|"/api/* rewrite"| Render["Render (FastAPI 0.162.2)"]
    Render -->|"SQLAlchemy / psycopg"| PG[("PostgreSQL")]
    Render -->|"Lifespan Singleton"| ML70K["ml_cvd_70k HistGradientBoosting"]
    Render -->|"Lazy lru_cache"| MLUCI["ml/ Legacy UCI RandomForest"]
    Render -->|"httpx async"| Gemini["Google Gemini API"]
    User -->|"Direct HTTPS"| OSM["OSM Nominatim & Overpass"]
```

### 7.2 70K CVD Prediction & Persistence Flow
```mermaid
sequenceDiagram
    participant UI as HeartAssessment.jsx
    participant Client as cvdClient.js
    participant API as cvd_assessments.py
    participant Svc as cvd_assessment_service.py
    participant ML as HeartGuardPredictor
    participant DB as PostgreSQL

    UI->>Client: submit 11 CVD features
    Client->>API: POST /api/v1/cvd/assessments (Bearer JWT)
    API->>Svc: create_cvd_assessment(db, patient, payload)
    Svc->>ML: predict_record(record_data)
    ML-->>Svc: prob, class, quality_flags, features_processed
    Svc->>DB: INSERT INTO cvd_assessments
    DB-->>Svc: committed record (id)
    Svc-->>API: CvdAssessmentDetailResponse
    API-->>Client: 201 Created
    Client-->>UI: navigate /result?id=...
```

---

## 8. Integration Status, Technical Debt & Legacy Files

### Integration Status
- **Frontend ↔ Backend Auth & Profile:** Fully implemented.
- **Frontend ↔ Backend 70K CVD Prediction & History:** Fully implemented.
- **Frontend ↔ Backend Gemini AI Chat:** Fully implemented.
- **Frontend ↔ Backend Legacy UCI Assessments:** Backend implemented; frontend `getLegacyClevelandHistory` is unused.
- **SHAP Explainability ↔ Backend/Frontend:** Not implemented (offline-only in `ml_cvd_70k/reports/`).
- **Doctor Dashboard / Find Doctors / Heart Resources / Live Health:** Simulated/demo-only (`localStorage` or static arrays).

### Key Technical Debt & Legacy/Unused Files
1. **Nested Duplicate:** `backend/backend/` is an unused partial auth duplicate.
2. **Legacy Frontend Files:** `src/Pages/HeartAssessment.backup.jsx`, `src/Pages/Dashboard.jsx`, `src/GeminiTest.jsx` (targets `localhost:5000`), `src/ThemeToggle.jsx`, `src/App.css`, `src/Pages/{Login,Registration,ForgotPassword}.css`, `src/assets/{hero.png,react.svg,vite.svg}`, and unused UI exports (`Card.jsx`, `PageHeader.jsx`, `Select.jsx`).
3. **Unguarded Route:** `/doctor-dashboard` lacks `ProtectedRoute` and role enforcement.
4. **Config & Docs Drift:** `.env.example` omits `JWT_SECRET_KEY` and several backend settings; `README.md` status table is outdated; `backend/requirements-dev.txt` has `httpx2` typo; `ai_service.py` prompt still references only the 13-feature Random Forest model.
5. **Missing CI/CD & E2E:** `.github/workflows/` is absent; `tests/e2e/` and `frontend` test scripts are empty.
