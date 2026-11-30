# HeartGuard AI — Complete File Inventory

**Audit Date:** 2026-11-30  
**Repository:** `heartguard-ai` (Git HEAD: `c11fd97`)

---

## 1. Root & Infrastructure Files

| File Path | Type | Purpose & Responsibilities | Status |
| :--- | :--- | :--- | :--- |
| `.env.example` | Env Template | Defines `BACKEND_HOST`, `BACKEND_PORT`, `VITE_API_BASE_URL`, `DATABASE_URL`, `GEMINI_API_KEY` (missing `JWT_SECRET_KEY`, `SMTP_*`, `ML_CVD_*`) | Active (Incomplete) |
| `.gitignore` | Git Config | Ignores `node_modules/`, `dist/`, `.env*`, caches, and ML data/reports; un-ignores `ml_cvd_70k/models/{hist_gradient_boosting.joblib,model_metadata.json,MODEL_CARD.md}` | Active (Duplicate rules) |
| `.python-version` | Runtime Pin | Pins Python `3.13.7` | Active |
| `runtime.txt` | PaaS Pin | Pins `python-3.13.7` | Active |
| `README.md` | Documentation | Project overview, setup, and outdated status table | Active (Stale) |
| `design.md` | PRD | 1,108-line Frontend Redesign PRD & contract spec | Active |
| `.github/pull_request_template.md` | GitHub Template | PR checklist | Active |
| `.github/ISSUE_TEMPLATE/bug_report.md` | GitHub Template | Bug report template | Active |
| `HeartGuard-Frontend-Source.zip` | Archive | Tracked 181 KB snapshot of `frontend/src/` | Legacy / Redundant |
| `HeartGuard_AI_Project_Documentation.{docx,pdf}` | Docs | Tracked binary project documentation | Reference |

---

## 2. Backend (`backend/`)

### Core, DB, Models & Schemas
| File Path | Type | Purpose & Responsibilities | Status |
| :--- | :--- | :--- | :--- |
| `backend/app/main.py` | Python | FastAPI app entrypoint, CORS, `/api/v1` router mount, `lifespan` (DDL + `cvd_prediction_service` init) | Active |
| `backend/app/core/config.py` | Python | Pydantic `BaseSettings` loading `.env` / `backend/.env` | Active |
| `backend/app/core/dependencies.py` | Python | `get_current_patient` HTTPBearer JWT dependency | Active |
| `backend/app/core/security.py` | Python | Argon2id password hashing, HS256 JWT encode/decode, SHA-256 reset tokens | Active |
| `backend/app/db/base.py` | Python | SQLAlchemy 2.0 `DeclarativeBase` | Active |
| `backend/app/db/session.py` | Python | Sync `engine`, `SessionLocal`, `get_db` generator | Active |
| `backend/app/db/init_db.py` | Python | CLI `Base.metadata.create_all(bind=engine)` bootstrap | Active |
| `backend/app/models/patient.py` | Python | `patients` ORM model (auth + 9 optional profile fields) | Active |
| `backend/app/models/assessment.py` | Python | `assessments` ORM model (Legacy UCI 13-feature) | Active (Legacy) |
| `backend/app/models/cvd_assessment.py` | Python | `cvd_assessments` ORM model (70K CVD + `JSONB` flags/features) | Active |
| `backend/app/models/password_reset.py` | Python | `password_reset_tokens` ORM model | Active |
| `backend/app/schemas/auth.py` | Python | Register, login, forgot/reset password schemas | Active |
| `backend/app/schemas/patient.py` | Python | `PatientProfileResponse`, `PatientProfileUpdate` | Active |
| `backend/app/schemas/prediction.py` | Python | Legacy UCI `PatientFeatures`, `PredictionRequest/Response` | Active (Legacy) |
| `backend/app/schemas/assessment.py` | Python | Legacy UCI `AssessmentCreate/Response/HistoryResponse` | Active (Legacy) |
| `backend/app/schemas/cvd_prediction.py` | Python | 70K CVD strict request/response/batch/history schemas | Active |
| `backend/app/schemas/ai.py` | Python | `ChatMessage`, `ChatRequest`, `ChatResponse` | Active |

### Services, Endpoints, Migrations & Tests
| File Path | Type | Purpose & Responsibilities | Status |
| :--- | :--- | :--- | :--- |
| `backend/app/services/cvd_prediction_service.py` | Python | Singleton wrapper for `ml_cvd_70k/src/predict.py` | Active |
| `backend/app/services/cvd_assessment_service.py` | Python | 70K CVD inference + PostgreSQL persistence & ownership checks | Active |
| `backend/app/services/prediction_service.py` | Python | Wrapper for legacy `ml/src/prediction.py` | Active (Legacy) |
| `backend/app/services/ai_service.py` | Python | Async `httpx` client for Google Gemini API | Active |
| `backend/app/services/email_service.py` | Python | SMTP password reset emailer (logs link if unconfigured) | Active |
| `backend/app/api/v1/router.py` | Python | Aggregates all 8 v1 endpoint routers | Active |
| `backend/app/api/v1/endpoints/health.py` | Python | `GET /api/v1/health` | Active |
| `backend/app/api/v1/endpoints/auth.py` | Python | `/auth/{register,login,me,forgot-password,reset-password}` | Active |
| `backend/app/api/v1/endpoints/patients.py` | Python | `GET/PATCH /patients/me` | Active |
| `backend/app/api/v1/endpoints/predict.py` | Python | `POST /predict` (Legacy UCI) | Active (Legacy) |
| `backend/app/api/v1/endpoints/assessments.py` | Python | `POST/GET /assessments` (Legacy UCI) | Active (Legacy) |
| `backend/app/api/v1/endpoints/cvd_predict.py` | Python | `/cvd/{predict,predict/batch,health,metadata}` | Active |
| `backend/app/api/v1/endpoints/cvd_assessments.py` | Python | `POST/GET /cvd/assessments` | Active |
| `backend/app/api/v1/endpoints/ai.py` | Python | `POST /ai/chat` | Active |
| `backend/migrations/001_create_password_reset_tokens.sql` | SQL | Creates `password_reset_tokens` table & indexes | Active |
| `backend/migrations/002_add_patient_optional_profile_fields.sql` | SQL | Adds 9 optional columns to `patients` | Active |
| `backend/migrations/003_create_cvd_assessments.sql` | SQL | Creates `cvd_assessments` table & indexes | Active |
| `backend/tests/integration/test_*.py` | Python | 6 pytest integration suites (`api`, `patient_features`, `password_recovery`, `ai`, `cvd_predict`, `cvd_assessments`) | Active |
| `backend/backend/app/*` | Python | 4 early registration-only files | Unused Duplicate |

---

## 3. Frontend (`frontend/`)

| File Path | Type | Purpose & Responsibilities | Status |
| :--- | :--- | :--- | :--- |
| `frontend/package.json` | JSON | React 19.3.1, Vite 8.3.6, Tailwind 4.3.4, Leaflet, GSAP | Active |
| `frontend/vite.config.js` | JS | Vite plugins & `/api` proxy to `127.0.0.1:8000` | Active |
| `frontend/vercel.json` | JSON | `/api/*` rewrite to Render + SPA fallback | Active |
| `frontend/index.html` | HTML | Root HTML + pre-hydration theme/a11y script | Active |
| `frontend/src/main.jsx` | JSX | Mounts `<App />` and base CSS | Active |
| `frontend/src/App.jsx` | JSX | `BrowserRouter`, `ThemeProvider`, global shells, lazy routes | Active |
| `frontend/src/api/authSession.js` | JS | `sessionStorage` JWT store & `exp` validation | Active |
| `frontend/src/api/backendHealth.js` | JS | Render cold-start probe & retry state machine | Active |
| `frontend/src/api/cvdClient.js` | JS | Typed HTTP client (`CvdApiError`) for all `/api/v1/*` calls | Active |
| `frontend/src/context/{ThemeContext,ThemeProvider,ThemeToggle}.jsx` | JSX | Theme, font size, language state & floating toggle | Active |
| `frontend/src/context/{useAuth,useBackendHealth,useTheme}.js` | JS | React hooks for auth, health, and theme | Active |
| `frontend/src/components/ProtectedRoute.jsx` | JSX | `ProtectedRoute` & `PublicOnlyAuthRoute` guards | Active |
| `frontend/src/components/ui/*` | JSX/CSS | `.hg-*` UI primitives (`Card`, `PageHeader`, `Select` unused) | Active |
| `frontend/src/Pages/Home.jsx` | JSX | Public landing page (`/`) | Active |
| `frontend/src/Pages/{Login,Registration,ForgotPassword,ResetPassword,AuthLayout}.jsx` | JSX | Authentication & password recovery pages | Active |
| `frontend/src/Pages/PDashboard.jsx` | JSX | Patient dashboard (`/dashboard`) | Active |
| `frontend/src/Pages/HeartAssessment.jsx` | JSX | 11-feature CVD screening form (`/assessment`) | Active |
| `frontend/src/Pages/AssessmentResult.jsx` | JSX | Result report, Patient/Dev views, PDF export (`/result`) | Active |
| `frontend/src/Pages/History.jsx` | JSX | Paginated CVD history & trend chart (`/history`) | Active |
| `frontend/src/Pages/Profile.jsx` | JSX | Patient profile CRUD & BMI preview (`/profile`) | Active |
| `frontend/src/Pages/HealthAwareness.jsx`, `HeartExplorer.jsx` | JSX | Cardiac education & SVG heart explorer | Active |
| `frontend/src/Emergency.jsx` | JSX | Leaflet + OSM/Overpass hospital locator (`/emergency`) | Active |
| `frontend/src/HeartAssistant.jsx` | JSX | Gemini AI chat (`/heart-assistant`) | Active |
| `frontend/src/{FindDoctors,DoctorDashboard,HeartResources}.jsx`, `Pages/LiveHealthMonitoring.jsx` | JSX | Simulated/demo features (`localStorage` / static data) | Active (Demo) |
| `frontend/src/Pages/HeartAssessment.backup.jsx`, `Dashboard.jsx`, `GeminiTest.jsx`, `ThemeToggle.jsx`, `App.css`, `assets/*` | Mixed | Legacy/backup/unused files | Unused / Legacy |

---

## 4. Machine Learning (`ml_cvd_70k/` & `ml/`)

| File Path | Type | Purpose & Responsibilities | Status |
| :--- | :--- | :--- | :--- |
| `ml_cvd_70k/data/raw/cardio_train.csv` | CSV | 70,000-row Kaggle CVD dataset (`;` delimited) | Active |
| `ml_cvd_70k/data/processed/split_indices.joblib` | Joblib | Stratified 49k / 10.5k / 10.5k split indices (`seed=42`) | Active |
| `ml_cvd_70k/models/hist_gradient_boosting.joblib` | Joblib | Frozen champion `HistGradientBoostingClassifier` (`410 KB`) | Active |
| `ml_cvd_70k/models/model_metadata.json` | JSON | Curated model schema, metrics & SHA-256 metadata | Active |
| `ml_cvd_70k/src/data_validation.py` | Python | Raw CSV schema & domain validator | Active |
| `ml_cvd_70k/src/preprocessing.py` | Python | Age days→years, physiological bounds masking to `NaN` | Active |
| `ml_cvd_70k/src/feature_engineering.py` | Python | Derives `bmi`, `pulse_pressure`, `map` (14 features) | Active |
| `ml_cvd_70k/src/train.py`, `evaluate.py`, `tune.py`, `threshold_analysis.py` | Python | Splitting, baseline training, tuning, threshold sweeps | Active |
| `ml_cvd_70k/src/calibrate.py` | Python | 5-fold CV Sigmoid & Isotonic calibration experiments | Active |
| `ml_cvd_70k/src/explain.py`, `explain_utils.py` | Python | Offline SHAP `TreeExplainer`, permutation importance, PDP | Active (Offline) |
| `ml_cvd_70k/src/robustness.py`, `subgroup_analysis.py`, `error_analysis.py` | Python | Sensitivity, subgroup fairness & error quadrant analysis | Active |
| `ml_cvd_70k/src/test_evaluation.py`, `recover_report.py` | Python | Locked one-time held-out test evaluation & log recovery | Active |
| `ml_cvd_70k/src/predict.py` | Python | Production `HeartGuardPredictor` with SHA-256 verification | Active |
| `ml_cvd_70k/tests/test_*.py` | Python | 9 pytest suites (219 collected tests) | Active |
| `ml/*` | Mixed | Legacy 918-record UCI Random Forest pipeline & models | Legacy (Active in `/predict`) |
