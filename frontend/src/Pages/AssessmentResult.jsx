import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  ArrowLeft,
  Bot,
  Check,
  Code2,
  Copy,
  FileDown,
  History as HistoryIcon,
  Printer,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Stethoscope,
  UserCheck,
  X,
} from "lucide-react";
import DashboardSidebar from "../DashboardSidebar";
import {
  Alert,
  Badge,
  Button,
  EmptyState,
  Skeleton,
  SkeletonGroup,
} from "../components/ui";
import {
  CvdApiError,
  clearAuthSession,
  getAuthToken,
  getCvdAssessmentDetail,
  sendAiChatMessage,
} from "../api/cvdClient";
import { downloadMedicalPdfReport } from "../utils/generateMedicalPdf";
import "./Assessment.css";

const QUALITY_FLAG_LABELS = {
  height_invalid: "Height Invalid / Missing",
  weight_invalid: "Weight Invalid / Missing",
  sbp_invalid: "Systolic BP Invalid / Missing",
  dbp_invalid: "Diastolic BP Invalid / Missing",
  bp_relationship_invalid: "Systolic <= Diastolic BP Flag",
  any_measurement_imputed: "Any Measurement Imputed",
};

const CHOLESTEROL_LABELS_PATIENT = {
  1: "Normal",
  2: "Above Normal",
  3: "Well Above Normal",
};

const CHOLESTEROL_LABELS_DEV = {
  1: "1 — Normal",
  2: "2 — Above Normal",
  3: "3 — Well Above Normal",
};

const GLUCOSE_LABELS_PATIENT = {
  1: "Normal",
  2: "Above Normal",
  3: "Well Above Normal",
};

const GLUCOSE_LABELS_DEV = {
  1: "1 — Normal",
  2: "2 — Above Normal",
  3: "3 — Well Above Normal",
};

const LEGACY_MAP = {
  cp: {
    1: "Typical Angina",
    2: "Atypical Angina",
    3: "Non-Anginal Pain",
    4: "Asymptomatic",
  },
  restecg: {
    0: "Normal",
    1: "ST-T Wave Abnormality",
    2: "Left Ventricular Hypertrophy",
  },
  slope: {
    1: "Upsloping",
    2: "Flat",
    3: "Downsloping",
  },
  thal: {
    3: "Normal",
    6: "Fixed Defect",
    7: "Reversible Defect",
  },
};

function formatGenderPatient(gender) {
  if (gender === 1) return "Female";
  if (gender === 2) return "Male";
  return "Not provided";
}

function formatGenderDev(gender) {
  if (gender === 1) return "Female (1)";
  if (gender === 2) return "Male (2)";
  return "Not provided";
}

function formatBinaryFlag(val, trueLabel = "Yes", falseLabel = "No") {
  if (val === 1) return trueLabel;
  if (val === 0) return falseLabel;
  return "Not provided";
}

function formatBloodPressurePatient(apHi, apLo) {
  if (
    apHi !== undefined &&
    apHi !== null &&
    apHi !== "" &&
    apLo !== undefined &&
    apLo !== null &&
    apLo !== ""
  ) {
    return `${apHi} / ${apLo} mmHg`;
  }
  return "Not provided";
}

function formatMeasurementDev(val, unit, anyImputed) {
  if (val !== undefined && val !== null && val !== "") {
    return `${val} ${unit}`;
  }
  return anyImputed ? "Not provided (pipeline imputed)" : "Not provided";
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

function deriveImportantFactors(cvd) {
  if (!cvd) return { attention: [], positive: [] };
  const attention = [];
  const positive = [];

  if (cvd.ap_hi !== null && cvd.ap_lo !== null) {
    if (cvd.ap_hi >= 140 || cvd.ap_lo >= 90) {
      attention.push(`Blood pressure ${cvd.ap_hi}/${cvd.ap_lo} mmHg is elevated`);
    } else if (cvd.ap_hi >= 130 || cvd.ap_lo >= 80) {
      attention.push(`Blood pressure ${cvd.ap_hi}/${cvd.ap_lo} mmHg is slightly above optimal`);
    } else {
      positive.push(`Blood pressure ${cvd.ap_hi}/${cvd.ap_lo} mmHg is in a healthy range`);
    }
  }

  if (cvd.cholesterol === 3) {
    attention.push("Cholesterol is well above normal");
  } else if (cvd.cholesterol === 2) {
    attention.push("Cholesterol is above normal");
  } else if (cvd.cholesterol === 1) {
    positive.push("Cholesterol level is normal");
  }

  if (cvd.gluc === 3) {
    attention.push("Blood glucose is well above normal");
  } else if (cvd.gluc === 2) {
    attention.push("Blood glucose is above normal");
  } else if (cvd.gluc === 1) {
    positive.push("Blood glucose level is normal");
  }

  if (cvd.smoke === 1) {
    attention.push("Tobacco use is reported");
  } else if (cvd.smoke === 0) {
    positive.push("Non-smoker");
  }

  if (cvd.active === 0) {
    attention.push("Physical activity is low");
  } else if (cvd.active === 1) {
    positive.push("Physically active lifestyle");
  }

  const bmiVal = Number(cvd.features_processed?.bmi);
  if (Number.isFinite(bmiVal)) {
    if (bmiVal >= 30) {
      attention.push(`Body Mass Index (${bmiVal.toFixed(1)} kg/m²) is in an elevated range`);
    } else if (bmiVal >= 25) {
      attention.push(`Body Mass Index (${bmiVal.toFixed(1)} kg/m²) is moderately above ideal`);
    } else if (bmiVal >= 18.5) {
      positive.push(`Body Mass Index (${bmiVal.toFixed(1)} kg/m²) is in a healthy range`);
    }
  }

  return { attention, positive };
}

function normalizeCvdRecord(state, loadedRecord, trimmedIdParam) {
  const matchingLoaded =
    loadedRecord && loadedRecord.forId === trimmedIdParam
      ? loadedRecord.data
      : null;
  const stateCvd =
    state?.cvdData &&
    (!trimmedIdParam ||
      (state.cvdData.id !== null &&
        state.cvdData.id !== undefined &&
        String(state.cvdData.id) === trimmedIdParam))
      ? state.cvdData
      : null;
  const source = matchingLoaded || stateCvd;

  if (source) {
    const isSaved = Boolean(matchingLoaded || state?.isSaved || source.id);
    const resolvedPatientName =
      state?.patientName ||
      (isSaved ? getStoredPatientName() : null) ||
      "Guest User";

    return {
      id: source.id ?? state?.assessmentId ?? null,
      patientName: resolvedPatientName,
      isSaved,
      createdAt: source.created_at || null,
      age: source.age,
      gender: source.gender,
      height: source.height,
      weight: source.weight,
      ap_hi: source.ap_hi,
      ap_lo: source.ap_lo,
      cholesterol: source.cholesterol,
      gluc: source.gluc,
      smoke: source.smoke,
      alco: source.alco,
      active: source.active,
      prediction_probability: Number(source.prediction_probability ?? 0),
      predicted_class: Number(source.predicted_class ?? 0),
      threshold: Number(source.threshold ?? 0.5),
      quality_flags: source.quality_flags || {},
      features_processed: source.features_processed || {},
      model_name:
        source.model_name ||
        source.model_metadata?.model_name ||
        "cardiovascular_model",
      model_version:
        source.model_version ??
        source.model_metadata?.model_version ??
        null,
      model_sha256:
        source.model_sha256 ||
        source.model_metadata?.model_sha256 ||
        "Not recorded",
      disclaimer:
        source.disclaimer ||
        "Statistical screening prototype output only. This evaluation does not constitute a medical diagnosis or clinical advice.",
      rawPayload: source,
    };
  }

  if (
    state?.prediction?.predicted_class !== undefined &&
    state?.patient?.cholesterol !== undefined
  ) {
    const pred = state.prediction;
    const pat = state.patient;
    const isSaved = Boolean(state?.isSaved || pred.id);
    const resolvedPatientName =
      state?.patientName ||
      (isSaved ? getStoredPatientName() : null) ||
      "Guest User";

    return {
      id: pred.id ?? state.assessmentId ?? null,
      patientName: resolvedPatientName,
      isSaved,
      createdAt: pred.created_at || null,
      age: pat.age,
      gender: pat.gender,
      height: pat.height ?? null,
      weight: pat.weight ?? null,
      ap_hi: pat.ap_hi ?? null,
      ap_lo: pat.ap_lo ?? null,
      cholesterol: pat.cholesterol,
      gluc: pat.gluc,
      smoke: pat.smoke,
      alco: pat.alco,
      active: pat.active,
      prediction_probability: Number(pred.prediction_probability ?? 0),
      predicted_class: Number(pred.predicted_class ?? 0),
      threshold: Number(pred.threshold ?? 0.5),
      quality_flags: pred.quality_flags || {},
      features_processed: pred.features_processed || {},
      model_name:
        pred.model_name || pred.model_metadata?.model_name || "cardiovascular_model",
      model_version:
        pred.model_version ?? pred.model_metadata?.model_version ?? null,
      model_sha256:
        pred.model_sha256 ||
        pred.model_metadata?.model_sha256 ||
        "Not recorded",
      disclaimer:
        pred.disclaimer ||
        "Statistical screening prototype output only. This evaluation does not constitute a medical diagnosis or clinical advice.",
      rawPayload: { patient: pat, prediction: pred },
    };
  }

  return null;
}

function buildPatientPlainSummary(cvd) {
  const { attention, positive } = deriveImportantFactors(cvd);
  const isHigher = cvd.predicted_class === 1;

  const lines = [
    `### Your Heart Health Assessment Explained`,
    ``,
    isHigher
      ? `Your assessment indicated a **higher cardiovascular risk pattern** based on the measurements you entered.`
      : `Your assessment indicated a **lower cardiovascular risk pattern** based on the measurements you entered.`,
    ``,
    `#### Summary of Your Submitted Information`,
    `- **Age & Gender**: ${cvd.age} years, ${formatGenderPatient(cvd.gender)}`,
    `- **Blood Pressure**: ${formatBloodPressurePatient(cvd.ap_hi, cvd.ap_lo)}`,
    `- **Cholesterol**: ${CHOLESTEROL_LABELS_PATIENT[cvd.cholesterol] || "Not provided"}`,
    `- **Blood Glucose**: ${GLUCOSE_LABELS_PATIENT[cvd.gluc] || "Not provided"}`,
    ``,
  ];

  if (attention.length > 0) {
    lines.push(`#### Factors Worth Paying Attention To`);
    for (const item of attention) lines.push(`- ${item}`);
    lines.push(``);
  }

  if (positive.length > 0) {
    lines.push(`#### Positive Health Indicators`);
    for (const item of positive) lines.push(`- ${item}`);
    lines.push(``);
  }

  lines.push(
    `#### Recommended Next Steps`,
    isHigher
      ? `- Share this report with a qualified doctor to review your blood pressure, cholesterol, and blood glucose.`
      : `- Keep up regular physical activity, balanced low-sodium meals, and routine medical checkups.`,
    ``,
    `> This informational screening tool is not a medical diagnosis. Always consult a licensed physician for clinical guidance.`
  );

  return lines.join("\n");
}

function buildDevSummary(cvd) {
  const probPct = (cvd.prediction_probability * 100).toFixed(2);
  const threshPct = (cvd.threshold * 100).toFixed(0);
  const imputed = Boolean(cvd.quality_flags?.any_measurement_imputed);
  const bmi = cvd.features_processed?.bmi;
  const pp = cvd.features_processed?.pulse_pressure;

  const lines = [
    `### Technical Model Output Breakdown`,
    ``,
    `- **Predicted Class**: **${cvd.predicted_class}** (${
      cvd.predicted_class === 1 ? "Above Decision Threshold" : "Below Decision Threshold"
    })`,
    `- **Model Probability Score**: **${probPct}%** (threshold: ${threshPct}%)`,
    `- **Model Artifact**: \`${cvd.model_name}\` ${cvd.model_version ? `v${cvd.model_version}` : ""}`,
    `- **Input Validation / Imputation**: ${imputed ? "Triggered" : "All raw inputs passed checks"}`,
  ];

  if (Number.isFinite(bmi) || Number.isFinite(pp)) {
    lines.push(
      `- **Processed Features**: ${
        Number.isFinite(bmi) ? `BMI ${Number(bmi).toFixed(1)} kg/m²` : ""
      }${Number.isFinite(bmi) && Number.isFinite(pp) ? " · " : ""}${
        Number.isFinite(pp) ? `Pulse Pressure ${Math.round(pp)} mmHg` : ""
      }`
    );
  }

  lines.push(``, `> ${cvd.disclaimer}`);
  return lines.join("\n");
}

function buildLocalLegacyPlainSummary(patient, prediction) {
  const predictedClass = Number(prediction?.prediction ?? 0);
  return [
    `### Archived Heart Assessment Summary`,
    ``,
    `- **Assessment Result**: ${predictedClass === 1 ? "Higher risk pattern" : "Lower risk pattern"}`,
    `- **Submitted Snapshot**: Age ${patient?.age ?? "N/A"} yrs, Blood Pressure ${
      patient?.trestbps ?? "N/A"
    } mmHg, Cholesterol ${patient?.chol ?? "N/A"} mg/dL.`,
    ``,
    `> Consult a qualified doctor for medical interpretation.`,
  ].join("\n");
}

export default function AssessmentResult() {
  const location = useLocation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const hasIdQuery = searchParams.has("id");
  const rawIdParam = searchParams.get("id");
  const trimmedIdParam = rawIdParam !== null ? rawIdParam.trim() : null;
  const isInvalidIdParam = Boolean(
    hasIdQuery &&
      (!trimmedIdParam ||
        !/^\d+$/.test(trimmedIdParam) ||
        Number(trimmedIdParam) <= 0)
  );
  const state = location.state || null;

  const [viewMode, setViewMode] = useState("patient");
  const [loadedRecord, setLoadedRecord] = useState(null);
  const [loadError, setLoadError] = useState(null);

  const [simplifyOpen, setSimplifyOpen] = useState(false);
  const [simplifyLoading, setSimplifyLoading] = useState(false);
  const [simplifyText, setSimplifyText] = useState("");
  const [simplifySourceLabel, setSimplifySourceLabel] = useState("");
  const [copiedKey, setCopiedKey] = useState("");

  useEffect(() => {
    if (!simplifyOpen) return;
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setSimplifyOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [simplifyOpen]);

  const hasStateCvd = Boolean(
    (state?.cvdData &&
      (!hasIdQuery ||
        (state.cvdData.id !== null &&
          state.cvdData.id !== undefined &&
          String(state.cvdData.id) === trimmedIdParam))) ||
      (!hasIdQuery &&
        state?.prediction?.predicted_class !== undefined &&
        state?.patient?.cholesterol !== undefined)
  );
  const hasLegacyState = Boolean(
    !hasIdQuery &&
      !hasStateCvd &&
      state?.patient &&
      state?.prediction &&
      state?.prediction?.positive_probability !== undefined
  );

  const hasMatchingLoaded = Boolean(
    hasIdQuery &&
      !isInvalidIdParam &&
      loadedRecord &&
      loadedRecord.forId === trimmedIdParam
  );
  const hasMatchingError = Boolean(
    hasIdQuery &&
      !isInvalidIdParam &&
      loadError &&
      loadError.forId === trimmedIdParam
  );

  const activeError = isInvalidIdParam
    ? {
        forId: trimmedIdParam,
        isAuthError: false,
        status: 400,
        message:
          "Invalid assessment ID. Please select a saved record from your Assessment History.",
      }
    : hasMatchingError
    ? loadError
    : null;

  const needsFetch = Boolean(
    hasIdQuery &&
      !isInvalidIdParam &&
      !hasStateCvd &&
      !hasLegacyState &&
      !hasMatchingLoaded &&
      !hasMatchingError
  );

  useEffect(() => {
    if (
      !hasIdQuery ||
      isInvalidIdParam ||
      hasStateCvd ||
      hasLegacyState ||
      hasMatchingLoaded
    ) {
      return;
    }

    let cancelled = false;
    const controller = new AbortController();
    async function loadDetail() {
      const tokenAtStart = getAuthToken();
      if (!tokenAtStart) {
        if (!cancelled) {
          setLoadError({
            forId: trimmedIdParam,
            isAuthError: true,
            status: 401,
            message:
              "Please sign in to view your saved heart assessment report.",
          });
        }
        return;
      }

      try {
        const detail = await getCvdAssessmentDetail(trimmedIdParam, {
          signal: controller.signal,
        });
        if (!cancelled) {
          setLoadedRecord({ forId: trimmedIdParam, data: detail });
          setLoadError(null);
        }
      } catch (err) {
        if (cancelled || err?.name === "AbortError") return;
        if (err instanceof CvdApiError && err.isAuthError) {
          clearAuthSession({ expectedToken: tokenAtStart });
          setLoadError({
            forId: trimmedIdParam,
            isAuthError: true,
            status: 401,
            message:
              "Your session expired. Sign in again to access saved assessment reports.",
          });
        } else if (err instanceof CvdApiError && err.status === 404) {
          setLoadError({
            forId: trimmedIdParam,
            isAuthError: false,
            status: 404,
            message: `Assessment #${trimmedIdParam} was not found or belongs to another account.`,
          });
        } else {
          setLoadError({
            forId: trimmedIdParam,
            isAuthError: false,
            status: err?.status || 500,
            message:
              err?.message || "Unable to load the saved assessment details.",
          });
        }
      }
    }

    loadDetail();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [
    hasIdQuery,
    trimmedIdParam,
    isInvalidIdParam,
    hasStateCvd,
    hasLegacyState,
    hasMatchingLoaded,
  ]);

  const cvd = isInvalidIdParam
    ? null
    : normalizeCvdRecord(state, loadedRecord, hasIdQuery ? trimmedIdParam : null);
  const legacyPatient = hasLegacyState ? state.patient : null;
  const legacyPrediction = hasLegacyState ? state.prediction : null;

  const copyTextWithFeedback = async (text, key) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(""), 2000);
    } catch {
      // Clipboard blocked in restricted browser contexts
    }
  };

  const handleOpenSimplify = async () => {
    setSimplifyOpen(true);
    setSimplifyLoading(true);
    setSimplifyText("");
    setSimplifySourceLabel("");

    const promptMessage = cvd
      ? `Summarize this non-diagnostic cardiovascular health assessment in warm, plain patient-friendly English without technical machine-learning jargon: risk_pattern=${
          cvd.predicted_class === 1 ? "higher risk" : "lower risk"
        }, age=${cvd.age}, gender=${formatGenderPatient(
          cvd.gender
        )}, blood_pressure=${formatBloodPressurePatient(
          cvd.ap_hi,
          cvd.ap_lo
        )}, cholesterol=${
          CHOLESTEROL_LABELS_PATIENT[cvd.cholesterol] || cvd.cholesterol
        }, blood_sugar=${
          GLUCOSE_LABELS_PATIENT[cvd.gluc] || cvd.gluc
        }, smoke=${cvd.smoke === 1 ? "yes" : "no"}, alcohol=${
          cvd.alco === 1 ? "yes" : "no"
        }, physically_active=${cvd.active === 1 ? "yes" : "no"}.`
      : `Summarize this heart assessment snapshot in plain non-diagnostic English: risk=${
          Number(legacyPrediction?.prediction ?? 0) === 1 ? "higher" : "lower"
        }, age=${legacyPatient?.age}, bp=${legacyPatient?.trestbps}, chol=${
          legacyPatient?.chol
        }.`;

    try {
      const data = await sendAiChatMessage({
        message: promptMessage.slice(0, 1950),
        history: [],
        language: "English",
        requireAuth: false,
        timeoutMs: 30000,
      });

      if (data?.reply) {
        setSimplifyText(data.reply);
        setSimplifySourceLabel("HeartGuard Health Explainer");
      } else {
        throw new Error("Empty AI reply");
      }
    } catch {
      setSimplifyText(
        cvd
          ? viewMode === "developer"
            ? buildDevSummary(cvd)
            : buildPatientPlainSummary(cvd)
          : buildLocalLegacyPlainSummary(legacyPatient, legacyPrediction)
      );
      setSimplifySourceLabel("Structured Summary Explainer");
    } finally {
      setSimplifyLoading(false);
    }
  };

  const handleDownloadPdf = () => {
    if (cvd) {
      downloadMedicalPdfReport({
        schemaType: "cvd",
        viewMode,
        patientName: cvd.patientName,
        assessmentId: cvd.id ?? "Guest",
        dateString: cvd.createdAt
          ? new Date(cvd.createdAt).toLocaleString("en-IN")
          : new Date().toLocaleString("en-IN"),
        modelName: cvd.model_name,
        modelVersion: cvd.model_version,
        modelSha256: cvd.model_sha256,
        prediction: cvd.predicted_class,
        probability: cvd.prediction_probability,
        threshold: cvd.threshold,
        parameters: {
          age: cvd.age,
          gender: cvd.gender,
          height: cvd.height,
          weight: cvd.weight,
          ap_hi: cvd.ap_hi,
          ap_lo: cvd.ap_lo,
          cholesterol: cvd.cholesterol,
          gluc: cvd.gluc,
          smoke: cvd.smoke,
          alco: cvd.alco,
          active: cvd.active,
        },
        qualityFlags: cvd.quality_flags,
        featuresProcessed: cvd.features_processed,
        disclaimer: cvd.disclaimer,
      });
      return;
    }

    if (legacyPatient && legacyPrediction) {
      const p = legacyPatient;
      downloadMedicalPdfReport({
        schemaType: "legacy",
        viewMode,
        patientName:
          p.name || p.full_name || getStoredPatientName() || "Patient",
        assessmentId: state?.assessmentId || legacyPrediction.id || "Saved",
        dateString: legacyPrediction.created_at
          ? new Date(legacyPrediction.created_at).toLocaleString("en-IN")
          : new Date().toLocaleString("en-IN"),
        modelName: legacyPrediction.model_name || "Historical Screening",
        modelVersion: "Archived",
        prediction: legacyPrediction.prediction ?? 0,
        probability: legacyPrediction.positive_probability ?? 0,
        threshold: legacyPrediction.threshold ?? 0.5,
        parameters: {
          age: p.age,
          sex: p.sex,
          cpLabel: LEGACY_MAP.cp[p.cp] || p.cp,
          trestbps: p.trestbps,
          chol: p.chol,
          fbsLabel: p.fbs === 1 ? "> 120 mg/dL" : "<= 120 mg/dL",
          restecgLabel: LEGACY_MAP.restecg[p.restecg] || p.restecg,
          thalach: p.thalach,
          exangLabel: p.exang === 1 ? "Yes" : "No",
          oldpeak: p.oldpeak,
          slopeLabel: LEGACY_MAP.slope[p.slope] || p.slope,
          ca: p.ca,
          thalLabel: LEGACY_MAP.thal[p.thal] || p.thal,
        },
      });
    }
  };

  if (needsFetch) {
    return (
      <div className="result-page">
        <DashboardSidebar />
        <main className="result-page-main">
          <div className="result-container" role="status" aria-live="polite">
            <span className="sr-only">Loading assessment report...</span>
            <div className="result-card">
              <SkeletonGroup>
                <Skeleton width="180px" height="20px" />
                <Skeleton variant="heading" width="52%" height="30px" />
                <Skeleton width="74%" />
              </SkeletonGroup>
            </div>
            <div className="result-card">
              <SkeletonGroup>
                <Skeleton variant="heading" width="44%" />
                <Skeleton width="100%" height="58px" />
                <Skeleton width="86%" />
              </SkeletonGroup>
            </div>
          </div>
        </main>
      </div>
    );
  }

  if (activeError || (!cvd && !legacyPrediction)) {
    return (
      <div className="result-page">
        <DashboardSidebar />
        <main className="result-page-main">
          <div className="result-container">
            <EmptyState
              icon={ShieldAlert}
              title="Assessment Result Unavailable"
              description={
                activeError?.message ||
                "No assessment data was found. Start a heart health assessment or open a saved report from your history."
              }
              action={
                activeError?.isAuthError ? (
                  <Link to="/login" className="hg-btn hg-btn--primary hg-btn--md">
                    Sign In to Continue
                  </Link>
                ) : (
                  <Button
                    type="button"
                    variant="primary"
                    size="md"
                    leftIcon={<RotateCcw size={16} aria-hidden="true" />}
                    onClick={() => navigate("/assessment")}
                  >
                    New Heart Assessment
                  </Button>
                )
              }
              secondaryAction={
                <Button
                  type="button"
                  variant="secondary"
                  size="md"
                  leftIcon={<HistoryIcon size={16} aria-hidden="true" />}
                  onClick={() => navigate("/history")}
                >
                  Open History
                </Button>
              }
            />
          </div>
        </main>
      </div>
    );
  }

  const isPatientView = viewMode === "patient";

  const handleDiscussAssessment = () => {
    if (!cvd) return;
    const isElevated = cvd.predicted_class === 1;
    const factors = deriveImportantFactors(cvd);
    navigate("/heart-assistant", {
      state: {
        assessmentContext: {
          assessmentId: cvd.id ?? null,
          createdAt: cvd.createdAt || null,
          resultLabel: isElevated
            ? "Higher Risk Pattern Indicated"
            : "Lower Risk Pattern Indicated",
          summaryMetrics: {
            age: `${cvd.age} years`,
            gender: formatGenderPatient(cvd.gender),
            bloodPressure: formatBloodPressurePatient(cvd.ap_hi, cvd.ap_lo),
            cholesterol: CHOLESTEROL_LABELS_PATIENT[cvd.cholesterol] || "Not provided",
            bloodGlucose: GLUCOSE_LABELS_PATIENT[cvd.gluc] || "Not provided",
            bmi: Number.isFinite(cvd.features_processed?.bmi)
              ? `${Number(cvd.features_processed.bmi).toFixed(1)} kg/m²`
              : null,
            lifestyle: `${cvd.smoke === 1 ? "Smoker" : "Non-smoker"} · ${
              cvd.active === 1 ? "Physically active" : "Low physical activity"
            }`,
          },
          factorsToDiscuss: factors.attention,
          protectiveFactors: factors.positive,
        },
      },
    });
  };

  if (cvd) {
    const rawProbPercent = Math.min(100, Math.max(0, cvd.prediction_probability * 100));
    const probPercent = rawProbPercent.toFixed(2);
    const rawThreshPercent = Math.min(100, Math.max(0, cvd.threshold * 100));
    const threshPercent = rawThreshPercent.toFixed(0);
    const isElevatedRisk = cvd.predicted_class === 1;
    const anyImputed = Boolean(cvd.quality_flags?.any_measurement_imputed);
    const activeFlags = Object.entries(cvd.quality_flags || {});
    const factors = deriveImportantFactors(cvd);

    return (
      <div className="result-page">
        <DashboardSidebar />
        <main className="result-page-main">
          <div className="result-container">
            <section className="result-title-section">
              <div className="result-top-bar">
                <Link
                  to={cvd.isSaved ? "/history" : "/assessment"}
                  className="result-back-link"
                >
                  <ArrowLeft size={16} aria-hidden="true" />
                  <span>
                    {cvd.isSaved ? "Back to Assessment History" : "Back to Assessment Form"}
                  </span>
                </Link>

                <div className="result-view-toggle" role="tablist" aria-label="Report View Mode">
                  <button
                    type="button"
                    role="tab"
                    aria-selected={isPatientView}
                    className={`result-mode-btn ${isPatientView ? "active" : ""}`}
                    onClick={() => setViewMode("patient")}
                  >
                    <UserCheck size={15} aria-hidden="true" />
                    <span>Patient View</span>
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={!isPatientView}
                    className={`result-mode-btn ${!isPatientView ? "active" : ""}`}
                    onClick={() => setViewMode("developer")}
                  >
                    <Code2 size={15} aria-hidden="true" />
                    <span>Developer View</span>
                  </button>
                </div>
              </div>

              <h1>{isPatientView ? "Heart Health Assessment Result" : "Assessment Technical Diagnostics"}</h1>
              <p className="hg-tabular">
                {cvd.isSaved
                  ? `${isPatientView ? "Saved report" : `Assessment record #${cvd.id}`}${
                      cvd.createdAt
                        ? ` · ${new Date(cvd.createdAt).toLocaleString("en-IN")}`
                        : ""
                    }`
                  : "Unsaved guest evaluation · Sign in before submitting to save results to your history."}
              </p>
            </section>

            {isPatientView ? (
              <>
                {/* 1. Assessment Result */}
                <section className="result-card ai-result-card">
                  <div className="result-card-heading">
                    <h2>1. Assessment Result</h2>
                    <Badge
                      variant={isElevatedRisk ? "error" : "success"}
                      size="md"
                      dot
                    >
                      {isElevatedRisk
                        ? "Higher Risk Pattern Indicated"
                        : "Lower Risk Pattern Indicated"}
                    </Badge>
                  </div>

                  <div className="result-patient-hero">
                    <div className="result-patient-outcome">
                      <strong className={isElevatedRisk ? "is-elevated" : "is-lower"}>
                        {isElevatedRisk
                          ? "Your responses align with a higher cardiovascular risk pattern."
                          : "Your responses suggest a lower cardiovascular risk pattern."}
                      </strong>
                    </div>
                  </div>
                </section>

                {/* 2. What This Means */}
                <section className="result-card">
                  <div className="result-card-heading">
                    <h2>2. What This Means</h2>
                  </div>
                  <p className="result-meaning-copy">
                    {isElevatedRisk
                      ? "Several of your entered readings match patterns commonly linked with added cardiovascular strain. This automated screening result is not a medical diagnosis, and reviewing it with a qualified physician is recommended."
                      : "Your entered measurements align with lower overall cardiovascular strain based on this screening tool. Continuing balanced habits and regular preventive checkups supports lasting heart wellness."}
                  </p>
                </section>

                {/* 3. Key Health Information */}
                <section className="result-card">
                  <div className="result-card-heading">
                    <h2>3. Key Health Information</h2>
                  </div>

                  <div className="result-details-grid hg-tabular">
                    <div className="result-detail">
                      <span>Age &amp; Gender</span>
                      <strong>
                        {cvd.age} years · {formatGenderPatient(cvd.gender)}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Blood Pressure</span>
                      <strong>{formatBloodPressurePatient(cvd.ap_hi, cvd.ap_lo)}</strong>
                    </div>
                    <div className="result-detail">
                      <span>Cholesterol</span>
                      <strong>
                        {CHOLESTEROL_LABELS_PATIENT[cvd.cholesterol] || "Not provided"}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Blood Glucose</span>
                      <strong>
                        {GLUCOSE_LABELS_PATIENT[cvd.gluc] || "Not provided"}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Body Mass Index</span>
                      <strong>
                        {Number.isFinite(cvd.features_processed?.bmi)
                          ? `${Number(cvd.features_processed.bmi).toFixed(1)} kg/m²`
                          : "Not calculated"}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Lifestyle</span>
                      <strong>
                        {formatBinaryFlag(cvd.smoke, "Smoker", "Non-smoker")} ·{" "}
                        {formatBinaryFlag(cvd.active, "Active", "Low Activity")}
                      </strong>
                    </div>
                  </div>
                </section>

                {/* 4. Factors to Discuss */}
                <section className="result-card">
                  <div className="result-card-heading">
                    <h2>4. Factors to Discuss</h2>
                  </div>

                  {factors.attention.length > 0 ? (
                    <ul className="result-factor-list">
                      {factors.attention.map((item) => (
                        <li key={item}>{item} — consider reviewing with a clinician.</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="result-meaning-copy">
                      No major blood pressure, lab, or lifestyle elevations stood out in the information entered; keep checking these periodically with a doctor.
                    </p>
                  )}
                </section>

                {/* 5. Suggested Next Steps */}
                <section className="result-card">
                  <div className="result-card-heading">
                    <h2>5. Suggested Next Steps</h2>
                  </div>

                  <ul className="result-next-steps-list">
                    <li>
                      Share this summary with a doctor if you have questions about your blood pressure, cholesterol, or glucose readings.
                    </li>
                    <li>
                      Maintain regular physical activity, balanced meals, and periodic routine checkups.
                    </li>
                  </ul>

                  <div className="result-feature-actions">
                    <Button
                      type="button"
                      variant="primary"
                      size="md"
                      leftIcon={<Bot size={16} aria-hidden="true" />}
                      onClick={handleDiscussAssessment}
                    >
                      Discuss This Assessment
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      size="md"
                      leftIcon={<FileDown size={16} aria-hidden="true" />}
                      onClick={handleDownloadPdf}
                    >
                      Download PDF Summary
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="md"
                      leftIcon={<Sparkles size={16} aria-hidden="true" />}
                      onClick={handleOpenSimplify}
                    >
                      Quick Plain Guide
                    </Button>
                    <Link to="/find-doctors" className="hg-btn hg-btn--outline hg-btn--md">
                      <Stethoscope size={15} aria-hidden="true" />
                      <span>Find Doctors</span>
                    </Link>
                  </div>
                </section>

                {/* 6. Medical Disclaimer */}
                <Alert
                  variant="info"
                  title="6. Medical Disclaimer"
                  className="result-notice-alert"
                >
                  <p>
                    This screening report provides informational health guidance only and is{" "}
                    <strong>not a medical diagnosis</strong>. Never alter medications without physician guidance. For chest pain, shortness of breath, dizziness, or fainting, seek emergency care (112) immediately.
                  </p>
                </Alert>
              </>
            ) : (
              <>
                {/* DEVELOPER VIEW: Structured Technical Diagnostics */}
                <section className="result-card ai-result-card">
                  <div className="result-card-heading">
                    <h2>Model Metadata &amp; Classification Output</h2>
                    <Badge
                      variant={isElevatedRisk ? "error" : "success"}
                      size="md"
                      dot
                      tabular
                    >
                      {isElevatedRisk
                        ? "Predicted Class: 1 (Above Threshold)"
                        : "Predicted Class: 0 (Below Threshold)"}
                    </Badge>
                  </div>

                  <div className="result-details-grid hg-tabular">
                    <div className="result-detail">
                      <span>Model Probability</span>
                      <strong>{probPercent}%</strong>
                    </div>
                    <div className="result-detail">
                      <span>Predicted Class / Threshold</span>
                      <strong>
                        Class {cvd.predicted_class} (Threshold {threshPercent}%)
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Assessment Record ID</span>
                      <strong>
                        {cvd.id !== null ? `#${cvd.id}` : "Guest Preview (Unsaved)"}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Model Architecture &amp; Version</span>
                      <strong className="hg-mono">
                        {cvd.model_name}{cvd.model_version ? ` (v${cvd.model_version})` : ""}
                      </strong>
                    </div>
                    <div className="result-detail result-detail-full">
                      <span>Verified Model SHA-256 Artifact Hash</span>
                      <strong className="hg-mono result-hash-code">
                        {cvd.model_sha256}
                      </strong>
                    </div>
                  </div>

                  <div className="result-scale-panel">
                    <div className="result-scale-header hg-tabular">
                      <span>Calibrated Probability vs Classification Threshold</span>
                      <strong>{probPercent}%</strong>
                    </div>

                    <div
                      className="probability-bar-track"
                      role="meter"
                      aria-label="Model prediction probability"
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={Number(probPercent)}
                    >
                      <div
                        className={`probability-bar-fill ${
                          isElevatedRisk ? "fill-high" : "fill-low"
                        }`}
                        style={{
                          width: `${Math.max(2, rawProbPercent)}%`,
                        }}
                      />
                      <div
                        className="probability-threshold-marker"
                        style={{ left: `${rawThreshPercent}%` }}
                        title={`Classification threshold: ${threshPercent}%`}
                        aria-hidden="true"
                      />
                    </div>

                    <div className="probability-scale-ticks hg-tabular" aria-hidden="true">
                      <span>0%</span>
                      <span>25%</span>
                      <span className="scale-tick-threshold">Threshold: {threshPercent}%</span>
                      <span>75%</span>
                      <span>100%</span>
                    </div>

                    <p className="result-scale-caption hg-tabular">
                      Statistical output: <strong>{probPercent}%</strong> model probability (threshold{" "}
                      <strong>{threshPercent}%</strong>).
                    </p>
                  </div>

                  <div className="result-feature-actions">
                    <Button
                      type="button"
                      variant="primary"
                      size="md"
                      leftIcon={<Sparkles size={16} aria-hidden="true" />}
                      onClick={handleOpenSimplify}
                    >
                      Technical Breakdown
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      size="md"
                      leftIcon={<FileDown size={16} aria-hidden="true" />}
                      onClick={handleDownloadPdf}
                    >
                      Download Technical PDF
                    </Button>
                  </div>
                </section>

                {/* Measurement Validation & Imputation Audit */}
                <section className="result-card">
                  <div className="result-card-heading">
                    <h2>Measurement Validation &amp; Imputation Audit</h2>
                    <Badge variant={anyImputed ? "warning" : "success"} size="sm" dot>
                      {anyImputed ? "Imputation Triggered" : "All Inputs Valid"}
                    </Badge>
                  </div>

                  {anyImputed ? (
                    <Alert
                      variant="warning"
                      title="Optional / Out-of-Range Imputation Notice"
                      className="result-inline-alert"
                    >
                      <p>
                        One or more optional physical measurements (height, weight,
                        systolic BP, or diastolic BP) were blank or flagged for
                        pipeline correction. Baseline cohort values were imputed inside{" "}
                        <code>features_processed</code> without modifying stored raw inputs.
                      </p>
                    </Alert>
                  ) : (
                    <p className="result-audit-copy">
                      All provided measurements passed schema and plausibility range checks without pipeline imputation.
                    </p>
                  )}

                  <div className="result-symptoms">
                    {activeFlags.length > 0 ? (
                      activeFlags.map(([flagKey, isFlagged]) => (
                        <Badge
                          key={flagKey}
                          variant={isFlagged ? "warning" : "neutral"}
                          size="md"
                          dot
                        >
                          {QUALITY_FLAG_LABELS[flagKey] || flagKey}:{" "}
                          {isFlagged ? "Flagged" : "OK"}
                        </Badge>
                      ))
                    ) : (
                      <Badge variant="neutral" size="md">
                        No quality flags reported
                      </Badge>
                    )}
                  </div>
                </section>

                {/* Raw Inputs & Processed Features */}
                <section className="result-card">
                  <div className="result-card-heading">
                    <h2>Raw Inputs &amp; Processed Model Features</h2>
                  </div>

                  <div className="result-details-grid hg-tabular">
                    <div className="result-detail">
                      <span>age</span>
                      <strong>{cvd.age} years</strong>
                    </div>
                    <div className="result-detail">
                      <span>gender</span>
                      <strong>{formatGenderDev(cvd.gender)}</strong>
                    </div>
                    <div className="result-detail">
                      <span>height (Raw Input)</span>
                      <strong>{formatMeasurementDev(cvd.height, "cm", anyImputed)}</strong>
                    </div>
                    <div className="result-detail">
                      <span>weight (Raw Input)</span>
                      <strong>{formatMeasurementDev(cvd.weight, "kg", anyImputed)}</strong>
                    </div>
                    <div className="result-detail">
                      <span>ap_hi (Systolic BP Raw)</span>
                      <strong>{formatMeasurementDev(cvd.ap_hi, "mmHg", anyImputed)}</strong>
                    </div>
                    <div className="result-detail">
                      <span>ap_lo (Diastolic BP Raw)</span>
                      <strong>{formatMeasurementDev(cvd.ap_lo, "mmHg", anyImputed)}</strong>
                    </div>
                    <div className="result-detail">
                      <span>cholesterol</span>
                      <strong>
                        {CHOLESTEROL_LABELS_DEV[cvd.cholesterol] || cvd.cholesterol}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>gluc</span>
                      <strong>{GLUCOSE_LABELS_DEV[cvd.gluc] || cvd.gluc}</strong>
                    </div>
                    <div className="result-detail">
                      <span>smoke / alco / active</span>
                      <strong className="hg-mono">
                        {cvd.smoke} / {cvd.alco} / {cvd.active}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>
                        Processed BMI {anyImputed ? "(Uses Imputed Values)" : "(Derived)"}
                      </span>
                      <strong>
                        {Number.isFinite(cvd.features_processed?.bmi)
                          ? `${Number(cvd.features_processed.bmi).toFixed(2)} kg/m²`
                          : "Not reported"}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Processed Pulse Pressure</span>
                      <strong>
                        {Number.isFinite(cvd.features_processed?.pulse_pressure)
                          ? `${Number(cvd.features_processed.pulse_pressure).toFixed(1)} mmHg`
                          : "Not reported"}
                      </strong>
                    </div>
                    <div className="result-detail">
                      <span>Processed Mean Arterial Pressure (MAP)</span>
                      <strong>
                        {Number.isFinite(cvd.features_processed?.map)
                          ? `${Number(cvd.features_processed.map).toFixed(1)} mmHg`
                          : "Not reported"}
                      </strong>
                    </div>
                  </div>

                  <details className="result-raw-payload-details">
                    <summary>Inspect Raw Record Payload</summary>
                    <pre className="result-raw-json-pre">
                      {JSON.stringify(cvd.rawPayload, null, 2)}
                    </pre>
                  </details>
                </section>

                <Alert
                  variant="info"
                  title="Prototype Disclaimer"
                  className="result-notice-alert"
                >
                  <p>{cvd.disclaimer}</p>
                </Alert>
              </>
            )}

            <div className="result-actions">
              <Button
                type="button"
                variant="primary"
                size="lg"
                leftIcon={<RotateCcw size={18} aria-hidden="true" />}
                onClick={() => navigate("/assessment")}
              >
                New Assessment
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="lg"
                leftIcon={<HistoryIcon size={18} aria-hidden="true" />}
                onClick={() => navigate("/history")}
              >
                Assessment History
              </Button>
              <Button
                type="button"
                variant="outline"
                size="lg"
                leftIcon={<Printer size={18} aria-hidden="true" />}
                onClick={() => window.print()}
              >
                Print Summary
              </Button>
            </div>
          </div>
        </main>

        {simplifyOpen && (
          <div
            className="simplify-modal-backdrop"
            onClick={() => setSimplifyOpen(false)}
          >
            <div
              className="simplify-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="simplify-modal-title"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="simplify-modal-header">
                <div className="simplify-modal-title-group">
                  <div className="simplify-modal-icon">
                    <Sparkles size={20} aria-hidden="true" />
                  </div>
                  <div>
                    <h3 id="simplify-modal-title">
                      {isPatientView ? "Plain-Language Assessment Guide" : "Technical Diagnostic Summary"}
                    </h3>
                    <p>{simplifySourceLabel || "Generating explanation..."}</p>
                  </div>
                </div>
                <button
                  type="button"
                  className="simplify-close-btn"
                  onClick={() => setSimplifyOpen(false)}
                  aria-label="Close modal"
                >
                  <X size={20} aria-hidden="true" />
                </button>
              </div>
              <div className="simplify-modal-body">
                {simplifyLoading ? (
                  <div className="simplify-loading-skeleton" role="status" aria-live="polite">
                    <span className="sr-only">Generating summary...</span>
                    <SkeletonGroup>
                      <Skeleton variant="heading" width="56%" />
                      <Skeleton width="95%" />
                      <Skeleton width="88%" />
                      <Skeleton width="76%" />
                    </SkeletonGroup>
                  </div>
                ) : (
                  <div className="simplify-content-markdown">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {simplifyText}
                    </ReactMarkdown>
                  </div>
                )}
              </div>
              <div className="simplify-modal-footer">
                <span className="simplify-disclaimer-pill">
                  <ShieldAlert size={14} />
                  Non-diagnostic educational summary
                </span>
                <div className="simplify-footer-buttons">
                  <button
                    type="button"
                    className="btn-copy-explanation"
                    onClick={() => copyTextWithFeedback(simplifyText, "simplify")}
                    disabled={simplifyLoading || !simplifyText}
                  >
                    {copiedKey === "simplify" ? (
                      <>
                        <Check size={14} />
                        <span>Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy size={14} />
                        <span>Copy Summary</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    );
  }

  // Legacy archived compatibility route when navigated via direct location state
  const legacyPositive = Number(legacyPrediction.prediction ?? 0) === 1;

  return (
    <div className="result-page">
      <DashboardSidebar />
      <main className="result-page-main">
        <div className="result-container">
          <section className="result-title-section">
            <div className="result-top-bar">
              <Link to="/history" className="result-back-link">
                <ArrowLeft size={16} aria-hidden="true" />
                <span>Back to History</span>
              </Link>
            </div>
            <h1>Archived Assessment Record Summary</h1>
            <p className="hg-tabular">
              Saved{" "}
              {legacyPrediction.created_at
                ? new Date(legacyPrediction.created_at).toLocaleString("en-IN")
                : "previously"}
            </p>
          </section>

          <section className="result-card ai-result-card">
            <div className="result-card-heading">
              <h2>Assessment Outcome</h2>
              <Badge
                variant={legacyPositive ? "error" : "success"}
                size="md"
                dot
              >
                {legacyPositive ? "Higher Risk Pattern" : "Lower Risk Pattern"}
              </Badge>
            </div>

            <div className="result-feature-actions">
              <Button
                type="button"
                variant="primary"
                size="md"
                leftIcon={<Sparkles size={16} aria-hidden="true" />}
                onClick={handleOpenSimplify}
              >
                Explain in Simple Words
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="md"
                leftIcon={<FileDown size={16} aria-hidden="true" />}
                onClick={handleDownloadPdf}
              >
                Download PDF
              </Button>
            </div>
          </section>

          <section className="result-card">
            <div className="result-card-heading">
              <h2>Recorded Health Parameters</h2>
            </div>
            <div className="result-details-grid hg-tabular">
              <div className="result-detail">
                <span>Age</span>
                <strong>{legacyPatient.age} years</strong>
              </div>
              <div className="result-detail">
                <span>Gender</span>
                <strong>{legacyPatient.sex === 1 ? "Male" : "Female"}</strong>
              </div>
              <div className="result-detail">
                <span>Blood Pressure</span>
                <strong>{legacyPatient.trestbps} mmHg</strong>
              </div>
              <div className="result-detail">
                <span>Cholesterol</span>
                <strong>{legacyPatient.chol} mg/dL</strong>
              </div>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
