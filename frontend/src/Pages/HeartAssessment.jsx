import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  Check,
  Ruler,
  ShieldAlert,
  User,
} from "lucide-react";
import DashboardSidebar from "../DashboardSidebar";
import { Alert, Button, SelectControl } from "../components/ui";
import {
  CvdApiError,
  clearAuthSession,
  createCvdAssessment,
  getAuthToken,
  predictCvdGuest,
} from "../api/cvdClient";
import "./HeartAssessment.css";
import {
  CHOLESTEROL_BOUNDS,
  GLUCOSE_BOUNDS,
  interpretCholesterol,
  interpretGlucose,
} from "../utils/labInterpretation";

const INITIAL_FORM_STATE = {
  age: "",
  gender: "",
  height: "",
  weight: "",
  ap_hi: "",
  ap_lo: "",
  cholesterol: "",
  gluc: "",
  smoke: "",
  alco: "",
  active: "",
};

const MEASUREMENT_LIMITS = {
  height: { label: "Height", unit: "cm", min: 120, max: 220 },
  weight: { label: "Weight", unit: "kg", min: 30, max: 250 },
  ap_hi: { label: "Systolic Blood Pressure", unit: "mmHg", min: 70, max: 250 },
  ap_lo: { label: "Diastolic Blood Pressure", unit: "mmHg", min: 40, max: 150 },
};

function parseRequiredNumber(rawValue, fieldMeta) {
  const trimmed = String(rawValue ?? "").trim();
  if (trimmed === "") {
    return {
      value: null,
      error: `Please enter ${fieldMeta.label.toLowerCase()} (${fieldMeta.min}–${fieldMeta.max} ${fieldMeta.unit}).`,
    };
  }
  const parsed = Number(trimmed);
  if (!Number.isFinite(parsed)) {
    return {
      value: null,
      error: `${fieldMeta.label} must be a valid number (${fieldMeta.min}–${fieldMeta.max} ${fieldMeta.unit}).`,
    };
  }
  if (parsed < fieldMeta.min || parsed > fieldMeta.max) {
    return {
      value: null,
      error: `${fieldMeta.label} must be between ${fieldMeta.min} and ${fieldMeta.max} ${fieldMeta.unit}.`,
    };
  }
  return { value: parsed, error: null };
}

function getStoredPatientName() {
  try {
    const raw = sessionStorage.getItem("heartcarePatient");
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    const resolvedName = parsed?.name || parsed?.full_name;
    return typeof resolvedName === "string" && resolvedName.trim()
      ? resolvedName.trim()
      : null;
  } catch {
    return null;
  }
}

export default function HeartAssessment() {
  const navigate = useNavigate();
  const errorAlertRef = useRef(null);
  const submitLockRef = useRef(false);
  const [formData, setFormData] = useState(INITIAL_FORM_STATE);
  const [fieldErrors, setFieldErrors] = useState({});
  const [error, setError] = useState("");
  const [authExpired, setAuthExpired] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const isAuthenticated = Boolean(getAuthToken());

  const cholesterolInterpretation = interpretCholesterol(formData.cholesterol);
  const glucoseInterpretation = interpretGlucose(formData.gluc);

  const stepOneDone = Boolean(
    String(formData.age).trim() && String(formData.gender).trim()
  );
  const stepTwoDone = Boolean(
    String(formData.height).trim() &&
      String(formData.weight).trim() &&
      String(formData.ap_hi).trim() &&
      String(formData.ap_lo).trim()
  );
  const stepThreeDone = Boolean(
    cholesterolInterpretation.status === "valid" &&
      glucoseInterpretation.status === "valid" &&
      String(formData.smoke).trim() !== "" &&
      String(formData.alco).trim() !== "" &&
      String(formData.active).trim() !== ""
  );

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: value,
    }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
    if (error) setError("");
    if (authExpired) setAuthExpired(false);
  };

  const handleReset = () => {
    setFormData(INITIAL_FORM_STATE);
    setFieldErrors({});
    setError("");
    setAuthExpired(false);
  };

  const validateAndBuildPayload = () => {
    const nextFieldErrors = {};

    const rawAge = String(formData.age).trim();
    const age = Number(rawAge);
    if (rawAge === "" || !Number.isFinite(age) || age < 18 || age > 120) {
      nextFieldErrors.age = "Enter age between 18 and 120 years.";
    }

    const gender = Number.parseInt(formData.gender, 10);
    if (![1, 2].includes(gender)) {
      nextFieldErrors.gender = "Select Female or Male.";
    }

    const heightResult = parseRequiredNumber(formData.height, MEASUREMENT_LIMITS.height);
    if (heightResult.error) nextFieldErrors.height = heightResult.error;

    const weightResult = parseRequiredNumber(formData.weight, MEASUREMENT_LIMITS.weight);
    if (weightResult.error) nextFieldErrors.weight = weightResult.error;

    const apHiResult = parseRequiredNumber(formData.ap_hi, MEASUREMENT_LIMITS.ap_hi);
    if (apHiResult.error) nextFieldErrors.ap_hi = apHiResult.error;

    const apLoResult = parseRequiredNumber(formData.ap_lo, MEASUREMENT_LIMITS.ap_lo);
    if (apLoResult.error) nextFieldErrors.ap_lo = apLoResult.error;

    if (
      apHiResult.value !== null &&
      apLoResult.value !== null &&
      apLoResult.value >= apHiResult.value
    ) {
      nextFieldErrors.ap_lo = "Diastolic BP must be lower than Systolic BP.";
    }

    const cholesterolResult = interpretCholesterol(formData.cholesterol);
    if (cholesterolResult.status !== "valid") {
      nextFieldErrors.cholesterol = cholesterolResult.error;
    }

    const glucResult = interpretGlucose(formData.gluc);
    if (glucResult.status !== "valid") {
      nextFieldErrors.gluc = glucResult.error;
    }

    const smoke = Number.parseInt(formData.smoke, 10);
    if (![0, 1].includes(smoke)) {
      nextFieldErrors.smoke = "Select smoking status.";
    }

    const alco = Number.parseInt(formData.alco, 10);
    if (![0, 1].includes(alco)) {
      nextFieldErrors.alco = "Select alcohol intake status.";
    }

    const active = Number.parseInt(formData.active, 10);
    if (![0, 1].includes(active)) {
      nextFieldErrors.active = "Select physical activity status.";
    }

    const errorKeys = Object.keys(nextFieldErrors);
    if (errorKeys.length > 0) {
      return {
        fieldErrors: nextFieldErrors,
        error: nextFieldErrors[errorKeys[0]],
      };
    }

    return {
      payload: {
        age,
        gender,
        height: heightResult.value,
        weight: weightResult.value,
        ap_hi: apHiResult.value,
        ap_lo: apLoResult.value,
        cholesterol: cholesterolResult.tier,
        gluc: glucResult.tier,
        smoke,
        alco,
        active,
      },
    };
  };

  const hasInvertedBloodPressure = (() => {
    const hiTrim = String(formData.ap_hi).trim();
    const loTrim = String(formData.ap_lo).trim();
    if (!hiTrim || !loTrim) return false;
    const hi = Number(hiTrim);
    const lo = Number(loTrim);
    return Number.isFinite(hi) && Number.isFinite(lo) && lo >= hi;
  })();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitLockRef.current || isSubmitting) return;

    const validation = validateAndBuildPayload();
    if (validation.error) {
      setFieldErrors(validation.fieldErrors || {});
      setError(validation.error);
      requestAnimationFrame(() => {
        errorAlertRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "center",
        });
      });
      return;
    }

    setFieldErrors({});
    setError("");
    setAuthExpired(false);
    submitLockRef.current = true;
    setIsSubmitting(true);

    const payload = validation.payload;
    const token = getAuthToken();

    try {
      if (token) {
        const detail = await createCvdAssessment(payload);
        navigate(`/result?id=${encodeURIComponent(detail.id)}`, {
          state: {
            schemaType: "cvd",
            assessmentId: detail.id,
            isSaved: true,
            patientName: getStoredPatientName(),
            cvdData: detail,
          },
        });
      } else {
        const prediction = await predictCvdGuest(payload);
        navigate("/result", {
          state: {
            schemaType: "cvd",
            assessmentId: null,
            isSaved: false,
            patientName: null,
            cvdData: {
              ...payload,
              prediction_probability: prediction.prediction_probability,
              predicted_class: prediction.predicted_class,
              threshold: prediction.threshold,
              quality_flags: prediction.quality_flags,
              features_processed: prediction.features_processed,
              model_name:
                prediction.model_metadata?.model_name || "cvd_70k_gbdt",
              model_version:
                prediction.model_metadata?.model_version || null,
              model_sha256:
                prediction.model_metadata?.model_sha256 || null,
              disclaimer: prediction.disclaimer,
            },
          },
        });
      }
    } catch (err) {
      if (err instanceof CvdApiError && err.isAuthError) {
        clearAuthSession({ expectedToken: token });
        setAuthExpired(true);
        setError(
          "Your session expired or is no longer valid. Please sign in again to save assessments, or resubmit as a guest."
        );
      } else {
        setError(
          err?.message ||
            "Unable to complete the cardiovascular model evaluation. Please try again."
        );
      }
    } finally {
      submitLockRef.current = false;
      setIsSubmitting(false);
    }
  };

  const completedSteps =
    (stepOneDone ? 1 : 0) + (stepTwoDone ? 1 : 0) + (stepThreeDone ? 1 : 0);
  const activeStep = !stepOneDone ? 1 : !stepTwoDone ? 2 : 3;
  const activeStepTitle =
    activeStep === 1
      ? "Demographics"
      : activeStep === 2
        ? "Body & BP"
        : "Labs & Lifestyle";
  const progressPct = Math.round((completedSteps / 3) * 100);

  return (
    <div className="assessment-page">
      <DashboardSidebar />

      <main className="assessment-page-main">
        <header className="assessment-header">
          <h1>Heart Health Assessment</h1>
        </header>

        <div className="assessment-container">
          <div className="assessment-heading">
            <p>
              Complete all required measurements and lifestyle factors to run
              your cardiovascular assessment.
            </p>
          </div>

          {/* Desktop Horizontal Stepper */}
          <div
            className="assessment-stepper-desktop hg-tabular"
            aria-label="Form completion progress"
          >
            <div className="stepper-track" aria-hidden="true">
              <div
                className="stepper-track-fill"
                style={{ width: `${stepTwoDone ? 100 : stepOneDone ? 50 : 0}%` }}
              />
            </div>

            {[
              { num: 1, title: "Demographics", done: stepOneDone },
              { num: 2, title: "Body & BP", done: stepTwoDone },
              { num: 3, title: "Labs & Lifestyle", done: stepThreeDone },
            ].map((step) => {
              const isActive = activeStep === step.num && !step.done;
              return (
                <div
                  key={step.num}
                  className={`stepper-node ${step.done ? "is-done" : ""} ${
                    isActive ? "is-active" : ""
                  }`}
                >
                  <span className="stepper-circle">
                    {step.done ? <Check size={14} strokeWidth={2.5} aria-hidden="true" /> : step.num}
                  </span>
                  <span className="stepper-label">{step.title}</span>
                </div>
              );
            })}
          </div>

          {/* Mobile Compact Progress Bar */}
          <div className="assessment-stepper-mobile hg-tabular" aria-label="Form completion progress">
            <div className="stepper-mobile-row">
              <span className="stepper-mobile-count">
                Step {activeStep} of 3 · {activeStepTitle}
              </span>
              <span className="stepper-mobile-pct">{progressPct}%</span>
            </div>
            <div className="stepper-mobile-track" aria-hidden="true">
              <div
                className="stepper-mobile-fill"
                style={{ width: `${Math.max(12, progressPct)}%` }}
              />
            </div>
          </div>

          <form
            className="assessment-form"
            onSubmit={handleSubmit}
            noValidate
          >
            {/* Section 1: Demographics */}
            <section className="assessment-section">
              <div className="section-title-wrap">
                <div className="section-icon-badge">
                  <User size={19} aria-hidden="true" />
                </div>
                <div>
                  <h3>1. Demographics</h3>
                </div>
              </div>

              <div className="assessment-grid">
                <div className={`form-group ${fieldErrors.age ? "has-error" : ""}`}>
                  <label htmlFor="age">
                    Age (Years) <span className="required-star">*</span>
                  </label>
                  <input
                    id="age"
                    type="number"
                    inputMode="numeric"
                    className="hg-tabular"
                    name="age"
                    placeholder="e.g. 52 (18–120)"
                    min="18"
                    max="120"
                    step="1"
                    value={formData.age}
                    onChange={handleChange}
                    aria-invalid={Boolean(fieldErrors.age)}
                    required
                  />
                  {fieldErrors.age ? (
                    <small className="field-error" role="alert">{fieldErrors.age}</small>
                  ) : (
                    <small className="input-hint">18–120 years</small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.gender ? "has-error" : ""}`}>
                  <label htmlFor="gender">
                    Gender <span className="required-star">*</span>
                  </label>
                  <SelectControl
                    id="gender"
                    name="gender"
                    value={formData.gender}
                    onChange={handleChange}
                    invalid={Boolean(fieldErrors.gender)}
                    required
                    placeholder="Select gender"
                    ariaLabel="Gender"
                    options={[
                      { value: "1", label: "Female" },
                      { value: "2", label: "Male" },
                    ]}
                  />
                  {fieldErrors.gender && (
                    <small className="field-error" role="alert">{fieldErrors.gender}</small>
                  )}
                </div>
              </div>
            </section>

            {/* Section 2: Required Physical Measurements & Blood Pressure */}
            <section className="assessment-section">
              <div className="section-title-wrap">
                <div className="section-icon-badge">
                  <Ruler size={19} aria-hidden="true" />
                </div>
                <div>
                  <h3>2. Physical Measurements &amp; Blood Pressure</h3>
                </div>
              </div>

              <div className="assessment-grid">
                <div className={`form-group ${fieldErrors.height ? "has-error" : ""}`}>
                  <label htmlFor="height">
                    Height (cm) <span className="required-star">*</span>
                  </label>
                  <input
                    id="height"
                    type="number"
                    inputMode="decimal"
                    className="hg-tabular"
                    name="height"
                    placeholder="e.g. 168 (120–220 cm)"
                    min="120"
                    max="220"
                    step="0.1"
                    value={formData.height}
                    onChange={handleChange}
                    aria-invalid={Boolean(fieldErrors.height)}
                    required
                  />
                  {fieldErrors.height ? (
                    <small className="field-error" role="alert">{fieldErrors.height}</small>
                  ) : (
                    <small className="input-hint">120–220 cm</small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.weight ? "has-error" : ""}`}>
                  <label htmlFor="weight">
                    Weight (kg) <span className="required-star">*</span>
                  </label>
                  <input
                    id="weight"
                    type="number"
                    inputMode="decimal"
                    className="hg-tabular"
                    name="weight"
                    placeholder="e.g. 70 (30–250 kg)"
                    min="30"
                    max="250"
                    step="0.1"
                    value={formData.weight}
                    onChange={handleChange}
                    aria-invalid={Boolean(fieldErrors.weight)}
                    required
                  />
                  {fieldErrors.weight ? (
                    <small className="field-error" role="alert">{fieldErrors.weight}</small>
                  ) : (
                    <small className="input-hint">30–250 kg</small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.ap_hi ? "has-error" : ""}`}>
                  <label htmlFor="ap_hi">
                    Systolic BP (mmHg) <span className="required-star">*</span>
                  </label>
                  <input
                    id="ap_hi"
                    type="number"
                    inputMode="numeric"
                    className="hg-tabular"
                    name="ap_hi"
                    placeholder="e.g. 120 (70–250)"
                    min="70"
                    max="250"
                    step="1"
                    value={formData.ap_hi}
                    onChange={handleChange}
                    aria-invalid={Boolean(fieldErrors.ap_hi)}
                    required
                  />
                  {fieldErrors.ap_hi ? (
                    <small className="field-error" role="alert">{fieldErrors.ap_hi}</small>
                  ) : (
                    <small className="input-hint">Upper reading (70–250 mmHg)</small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.ap_lo ? "has-error" : ""}`}>
                  <label htmlFor="ap_lo">
                    Diastolic BP (mmHg) <span className="required-star">*</span>
                  </label>
                  <input
                    id="ap_lo"
                    type="number"
                    inputMode="numeric"
                    className="hg-tabular"
                    name="ap_lo"
                    placeholder="e.g. 80 (40–150)"
                    min="40"
                    max="150"
                    step="1"
                    value={formData.ap_lo}
                    onChange={handleChange}
                    aria-invalid={Boolean(fieldErrors.ap_lo)}
                    required
                  />
                  {fieldErrors.ap_lo ? (
                    <small className="field-error" role="alert">{fieldErrors.ap_lo}</small>
                  ) : (
                    <small className="input-hint">Lower reading (40–150 mmHg)</small>
                  )}
                </div>
              </div>

              {hasInvertedBloodPressure && (
                <Alert
                  variant="warning"
                  title="Check Blood Pressure Values"
                  className="assessment-inline-alert-top"
                >
                  <p>
                    Diastolic BP must be lower than Systolic BP before submitting.
                  </p>
                </Alert>
              )}
            </section>

            {/* Section 3: Labs & Lifestyle */}
            <section className="assessment-section">
              <div className="section-title-wrap">
                <div className="section-icon-badge">
                  <Activity size={19} aria-hidden="true" />
                </div>
                <div>
                  <h3>3. Lab Categories &amp; Lifestyle</h3>
                </div>
              </div>

              <div className="assessment-grid assessment-grid--labs">
                <div className={`form-group ${fieldErrors.cholesterol ? "has-error" : ""}`}>
                  <label htmlFor="cholesterol">
                    Total Cholesterol (mg/dL) <span className="required-star">*</span>
                  </label>
                  <input
                    id="cholesterol"
                    name="cholesterol"
                    type="number"
                    inputMode="decimal"
                    step="any"
                    min={CHOLESTEROL_BOUNDS.min}
                    max={CHOLESTEROL_BOUNDS.max}
                    value={formData.cholesterol}
                    onChange={handleChange}
                    placeholder="e.g. 185"
                    aria-invalid={Boolean(fieldErrors.cholesterol)}
                    required
                  />
                  {cholesterolInterpretation.status === "valid" && (
                    <small className="lab-category-indicator">
                      {cholesterolInterpretation.categoryLabel} · Model category {cholesterolInterpretation.tier}
                    </small>
                  )}
                  {(fieldErrors.cholesterol ||
                    (cholesterolInterpretation.status === "below_normal"
                      ? cholesterolInterpretation.error
                      : null)) && (
                    <small className="field-error" role="alert">
                      {fieldErrors.cholesterol || cholesterolInterpretation.error}
                    </small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.gluc ? "has-error" : ""}`}>
                  <label htmlFor="gluc">
                    Blood Glucose (mg/dL) <span className="required-star">*</span>
                  </label>
                  <input
                    id="gluc"
                    name="gluc"
                    type="number"
                    inputMode="decimal"
                    step="any"
                    min={GLUCOSE_BOUNDS.min}
                    max={GLUCOSE_BOUNDS.max}
                    value={formData.gluc}
                    onChange={handleChange}
                    placeholder="e.g. 92"
                    aria-invalid={Boolean(
                      fieldErrors.gluc || glucoseInterpretation.status === "below_normal"
                    )}
                    required
                  />
                  {glucoseInterpretation.status === "valid" && (
                    <small className="lab-category-indicator">
                      {glucoseInterpretation.categoryLabel} · Model category {glucoseInterpretation.tier}
                    </small>
                  )}
                  {(fieldErrors.gluc ||
                    (glucoseInterpretation.status === "below_normal"
                      ? glucoseInterpretation.error
                      : null)) && (
                    <small className="field-error" role="alert">
                      {fieldErrors.gluc || glucoseInterpretation.error}
                    </small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.smoke ? "has-error" : ""}`}>
                  <label htmlFor="smoke">
                    Smoking Status <span className="required-star">*</span>
                  </label>
                  <SelectControl
                    id="smoke"
                    name="smoke"
                    value={formData.smoke}
                    onChange={handleChange}
                    invalid={Boolean(fieldErrors.smoke)}
                    required
                    placeholder="Select smoking status"
                    ariaLabel="Smoking Status"
                    options={[
                      { value: "0", label: "No" },
                      { value: "1", label: "Yes" },
                    ]}
                  />
                  {fieldErrors.smoke && (
                    <small className="field-error" role="alert">{fieldErrors.smoke}</small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.alco ? "has-error" : ""}`}>
                  <label htmlFor="alco">
                    Alcohol Intake <span className="required-star">*</span>
                  </label>
                  <SelectControl
                    id="alco"
                    name="alco"
                    value={formData.alco}
                    onChange={handleChange}
                    invalid={Boolean(fieldErrors.alco)}
                    required
                    placeholder="Select alcohol intake"
                    ariaLabel="Alcohol Intake"
                    options={[
                      { value: "0", label: "No" },
                      { value: "1", label: "Yes" },
                    ]}
                  />
                  {fieldErrors.alco && (
                    <small className="field-error" role="alert">{fieldErrors.alco}</small>
                  )}
                </div>

                <div className={`form-group ${fieldErrors.active ? "has-error" : ""}`}>
                  <label htmlFor="active">
                    Physical Activity <span className="required-star">*</span>
                  </label>
                  <SelectControl
                    id="active"
                    name="active"
                    value={formData.active}
                    onChange={handleChange}
                    invalid={Boolean(fieldErrors.active)}
                    required
                    placeholder="Select activity status"
                    ariaLabel="Physical Activity"
                    options={[
                      { value: "1", label: "Yes, Physically Active" },
                      { value: "0", label: "No, Inactive" },
                    ]}
                  />
                  {fieldErrors.active && (
                    <small className="field-error" role="alert">{fieldErrors.active}</small>
                  )}
                </div>
              </div>
            </section>

            <Alert
              variant="neutral"
              icon={<ShieldAlert size={18} aria-hidden="true" />}
              title="Informational Screening Notice"
            >
              <p>
                This cardiovascular assessment provides informational risk
                estimates only and is not a medical diagnosis. Discuss your
                results with a qualified healthcare professional.
              </p>
            </Alert>

            {error && (
              <div ref={errorAlertRef}>
                <Alert
                  variant="error"
                  onDismiss={() => {
                    setError("");
                    setAuthExpired(false);
                  }}
                  actions={
                    authExpired ? (
                      <Link to="/login" className="hg-btn hg-btn--outline hg-btn--sm">
                        Go to Sign In
                      </Link>
                    ) : null
                  }
                >
                  {error}
                </Alert>
              </div>
            )}

            <div className="assessment-actions-row">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                loading={isSubmitting}
                className="assessment-submit-btn"
              >
                {isSubmitting
                  ? "Analyzing Assessment..."
                  : isAuthenticated
                    ? "Evaluate & Save Assessment"
                    : "Get Assessment Result"}
              </Button>

              <Button
                type="button"
                variant="secondary"
                size="lg"
                onClick={handleReset}
                disabled={isSubmitting}
              >
                Clear Form
              </Button>
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}
