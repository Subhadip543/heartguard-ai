import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Calendar,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Code2,
  Copy,
  FileText,
  HeartPulse,
  History as HistoryIcon,
  RefreshCw,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import DashboardSidebar from "../DashboardSidebar";
import ProbabilityTrendChart from "../components/ProbabilityTrendChart";
import {
  Alert,
  Badge,
  EmptyState,
  Skeleton,
  SkeletonGroup,
} from "../components/ui";
import {
  CvdApiError,
  clearAuthSession,
  getAuthToken,
  getCvdAssessmentDetail,
  getCvdHistory,
} from "../api/cvdClient";
import "./History.css";

const PAGE_SIZE = 10;

const CHOL_LABELS = {
  1: "Normal",
  2: "Above Normal",
  3: "Well Above Normal",
};

const GLUC_LABELS = {
  1: "Normal",
  2: "Above Normal",
  3: "Well Above Normal",
};

const QUALITY_FLAG_DESCRIPTIONS = {
  height_invalid: "Height outside plausible bounds or omitted",
  weight_invalid: "Weight outside plausible bounds or omitted",
  sbp_invalid: "Systolic BP outside plausible bounds or omitted",
  dbp_invalid: "Diastolic BP outside plausible bounds or omitted",
  bp_relationship_invalid: "Systolic <= Diastolic BP plausibility check triggered",
  any_measurement_imputed: "One or more measurements imputed in pipeline",
};

function formatDateTime(isoStr) {
  if (!isoStr) return "Unknown date";
  try {
    return new Date(isoStr).toLocaleString("en-IN");
  } catch {
    return String(isoStr);
  }
}

function formatCompactDate(isoStr) {
  if (!isoStr) return "Not available";
  try {
    return new Date(isoStr).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return String(isoStr);
  }
}

function summarizeQualityFlags(flags) {
  if (!flags || typeof flags !== "object") return [];
  return Object.entries(flags)
    .filter(([, value]) => Boolean(value))
    .map(([key]) => key);
}

function derivePatientRiskFactors(detail) {
  if (!detail) return [];
  const factors = [];
  if (
    detail.ap_hi !== null &&
    detail.ap_hi !== undefined &&
    detail.ap_lo !== null &&
    detail.ap_lo !== undefined
  ) {
    if (detail.ap_hi >= 140 || detail.ap_lo >= 90) {
      factors.push(`Elevated blood pressure (${detail.ap_hi}/${detail.ap_lo} mmHg)`);
    } else if (detail.ap_hi >= 130 || detail.ap_lo >= 80) {
      factors.push(`Borderline blood pressure (${detail.ap_hi}/${detail.ap_lo} mmHg)`);
    }
  }
  if (detail.cholesterol >= 2) {
    factors.push(
      detail.cholesterol === 3 ? "Cholesterol well above normal" : "Cholesterol above normal"
    );
  }
  if (detail.gluc >= 2) {
    factors.push(
      detail.gluc === 3 ? "Blood sugar well above normal" : "Blood sugar above normal"
    );
  }
  if (detail.smoke === 1) factors.push("Current tobacco use");
  if (detail.active === 0) factors.push("Low physical activity");
  const bmiVal = Number(detail.features_processed?.bmi);
  if (Number.isFinite(bmiVal) && bmiVal >= 25) {
    factors.push(`Higher body mass index (${bmiVal.toFixed(1)} kg/m²)`);
  }
  return factors;
}

export default function History() {
  const navigate = useNavigate();
  const hasToken = Boolean(getAuthToken());

  const [viewMode, setViewMode] = useState("patient");
  const [authLost, setAuthLost] = useState(false);

  const [cvdItems, setCvdItems] = useState([]);
  const [cvdTotal, setCvdTotal] = useState(0);
  const [cvdOffset, setCvdOffset] = useState(0);
  const [cvdLoading, setCvdLoading] = useState(() => Boolean(getAuthToken()));
  const [cvdError, setCvdError] = useState("");

  const [cvdDetailsById, setCvdDetailsById] = useState({});
  const [cvdDetailLoading, setCvdDetailLoading] = useState({});
  const [cvdDetailError, setCvdDetailError] = useState({});
  const [expandedCvdIds, setExpandedCvdIds] = useState({});
  const [openingReportId, setOpeningReportId] = useState(null);

  const [copiedIdKey, setCopiedIdKey] = useState("");
  const [copyErrorByKey, setCopyErrorByKey] = useState({});

  useEffect(() => {
    if (!hasToken) return;

    let cancelled = false;
    const controller = new AbortController();
    const tokenAtStart = getAuthToken();
    async function loadInitialCvd() {
      try {
        const data = await getCvdHistory({
          limit: PAGE_SIZE,
          offset: 0,
          signal: controller.signal,
        });
        if (!cancelled) {
          setCvdItems(data.assessments || []);
          setCvdTotal(data.total || 0);
          setCvdOffset(data.offset || 0);
          setCvdError("");
        }
      } catch (err) {
        if (cancelled || err?.name === "AbortError") return;
        if (err instanceof CvdApiError && err.isAuthError) {
          clearAuthSession({ expectedToken: tokenAtStart });
          setAuthLost(true);
        } else {
          setCvdError(
            err?.message || "Failed to load heart assessment history."
          );
        }
      } finally {
        if (!cancelled) {
          setCvdLoading(false);
        }
      }
    }

    loadInitialCvd();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [hasToken]);

  const pageTrendPoints = useMemo(() => {
    if (!cvdItems || cvdItems.length < 2) return [];
    return [...cvdItems].reverse().map((item) => ({
      id: item.id,
      pct: Math.min(
        100,
        Math.max(0, Number(item.prediction_probability || 0) * 100)
      ),
      predictedClass: item.predicted_class,
      createdAt: item.created_at,
    }));
  }, [cvdItems]);

  if (!hasToken || authLost) {
    return <Navigate to="/login" replace />;
  }

  const fetchCvdPage = async (nextOffset) => {
    const tokenAtStart = getAuthToken();
    setCvdLoading(true);
    setCvdError("");
    try {
      const data = await getCvdHistory({
        limit: PAGE_SIZE,
        offset: Math.max(0, nextOffset),
      });
      setCvdItems(data.assessments || []);
      setCvdTotal(data.total || 0);
      setCvdOffset(data.offset ?? nextOffset);
    } catch (err) {
      if (err instanceof CvdApiError && err.isAuthError) {
        clearAuthSession({ expectedToken: tokenAtStart });
        setAuthLost(true);
      } else {
        setCvdError(err?.message || "Failed to fetch assessment history page.");
      }
    } finally {
      setCvdLoading(false);
    }
  };

  const ensureCvdDetail = async (assessmentId) => {
    if (cvdDetailsById[assessmentId]) {
      return cvdDetailsById[assessmentId];
    }

    const tokenAtStart = getAuthToken();
    setCvdDetailLoading((prev) => ({ ...prev, [assessmentId]: true }));
    setCvdDetailError((prev) => ({ ...prev, [assessmentId]: "" }));

    try {
      const detail = await getCvdAssessmentDetail(assessmentId);
      setCvdDetailsById((prev) => ({ ...prev, [assessmentId]: detail }));
      return detail;
    } catch (err) {
      if (err instanceof CvdApiError && err.isAuthError) {
        clearAuthSession({ expectedToken: tokenAtStart });
        setAuthLost(true);
      } else {
        const message =
          err instanceof CvdApiError && err.status === 404
            ? `Assessment #${assessmentId} was not found or belongs to another account.`
            : err?.message || `Failed to load details for #${assessmentId}.`;
        setCvdDetailError((prev) => ({ ...prev, [assessmentId]: message }));
      }
      return null;
    } finally {
      setCvdDetailLoading((prev) => ({ ...prev, [assessmentId]: false }));
    }
  };

  const handleToggleCvdExpand = async (assessmentId) => {
    const nextOpen = !expandedCvdIds[assessmentId];
    setExpandedCvdIds((prev) => ({ ...prev, [assessmentId]: nextOpen }));
    if (nextOpen && !cvdDetailsById[assessmentId]) {
      await ensureCvdDetail(assessmentId);
    }
  };

  const handleOpenCvdReport = async (assessmentId) => {
    setOpeningReportId(assessmentId);
    const detail = await ensureCvdDetail(assessmentId);
    setOpeningReportId(null);

    if (detail) {
      navigate(`/result?id=${encodeURIComponent(detail.id)}`, {
        state: {
          schemaType: "cvd",
          assessmentId: detail.id,
          isSaved: true,
          cvdData: detail,
        },
      });
    }
  };

  const copyJsonWithFeedback = async (key, payloadObj) => {
    setCopyErrorByKey((prev) => ({ ...prev, [key]: "" }));
    if (!navigator?.clipboard?.writeText) {
      setCopyErrorByKey((prev) => ({
        ...prev,
        [key]:
          "Clipboard access is unavailable in this browser context. Inspect the payload below to copy manually.",
      }));
      return;
    }
    try {
      await navigator.clipboard.writeText(JSON.stringify(payloadObj, null, 2));
      setCopiedIdKey(key);
      setTimeout(() => setCopiedIdKey(""), 2000);
    } catch {
      setCopyErrorByKey((prev) => ({
        ...prev,
        [key]:
          "Unable to write to clipboard (permission denied). Inspect the payload below to copy manually.",
      }));
    }
  };

  const handleCopyCvdJson = async (assessmentId) => {
    const detail = await ensureCvdDetail(assessmentId);
    if (!detail) return;
    await copyJsonWithFeedback(`cvd-${assessmentId}`, detail);
  };

  const currentPage = Math.floor(cvdOffset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(cvdTotal / PAGE_SIZE));
  const latestCvd = cvdItems[0] || null;
  const currentPageClass1Count = cvdItems.filter(
    (item) => item.predicted_class === 1
  ).length;
  const isPatientView = viewMode === "patient";

  return (
    <div className="history-container">
      <DashboardSidebar />

      <main className="history-main">
        <header className="history-header">
          <div>
            <h1>Assessment History</h1>
            <p>
              {isPatientView
                ? "Review your past heart health assessments, guidance, and saved reports."
                : "Inspect saved cardiovascular evaluations, model telemetry, validation audit flags, and raw payloads."}
            </p>
          </div>
          <Link to="/assessment" className="btn-view-full-report history-new-assessment-link">
            <span>New Assessment</span>
            <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </header>

        {/* Patient View / Developer View Selector */}
        <div className="history-controls-row">
          <div className="history-mode-toggle" role="tablist" aria-label="History View Mode">
            <button
              type="button"
              role="tab"
              aria-selected={viewMode === "patient"}
              className={`mode-btn ${viewMode === "patient" ? "active" : ""}`}
              onClick={() => setViewMode("patient")}
            >
              <UserCheck size={15} aria-hidden="true" />
              <span>Patient View</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={viewMode === "developer"}
              className={`mode-btn ${viewMode === "developer" ? "active" : ""}`}
              onClick={() => setViewMode("developer")}
            >
              <Code2 size={15} aria-hidden="true" />
              <span>Developer View</span>
            </button>
          </div>
        </div>

        {/* Summary Strip */}
        {isPatientView ? (
          <section className="history-summary hg-tabular" aria-label="Assessment Overview">
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <HistoryIcon size={22} />
              </span>
              <div>
                <h3>Saved Assessments</h3>
                <h2>{cvdTotal}</h2>
              </div>
            </div>
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <HeartPulse size={22} />
              </span>
              <div>
                <h3>Latest Result</h3>
                <h2>
                  {latestCvd
                    ? latestCvd.predicted_class === 1
                      ? "Higher Risk Pattern"
                      : "Lower Risk Pattern"
                    : "No Results Yet"}
                </h2>
              </div>
            </div>
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <Calendar size={22} />
              </span>
              <div>
                <h3>Most Recent Check</h3>
                <h2>{latestCvd ? formatCompactDate(latestCvd.created_at) : "--"}</h2>
              </div>
            </div>
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <ShieldCheck size={22} />
              </span>
              <div>
                <h3>Elevated Results (Page)</h3>
                <h2>
                  {currentPageClass1Count} of {cvdItems.length}
                </h2>
              </div>
            </div>
          </section>
        ) : (
          <section className="history-summary hg-tabular" aria-label="Developer Diagnostics Summary">
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <HistoryIcon size={22} />
              </span>
              <div>
                <h3>Saved Evaluations</h3>
                <h2>{cvdTotal}</h2>
              </div>
            </div>
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <Activity size={22} />
              </span>
              <div>
                <h3>Latest Model Probability</h3>
                <h2>
                  {latestCvd
                    ? `${(latestCvd.prediction_probability * 100).toFixed(2)}%`
                    : "N/A"}
                </h2>
              </div>
            </div>
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <FileText size={22} />
              </span>
              <div>
                <h3>Latest Predicted Class</h3>
                <h2>
                  {latestCvd
                    ? `Class ${latestCvd.predicted_class}`
                    : "None Yet"}
                </h2>
              </div>
            </div>
            <div className="history-summary-card">
              <span className="history-summary-icon" aria-hidden="true">
                <Check size={22} />
              </span>
              <div>
                <h3>Class 1 on Current Page</h3>
                <h2>
                  {currentPageClass1Count} / {cvdItems.length}
                </h2>
              </div>
            </div>
          </section>
        )}

        {!cvdLoading && !cvdError && pageTrendPoints.length >= 2 && (
          <ProbabilityTrendChart
            points={pageTrendPoints}
            patientFriendly={isPatientView}
            title={
              isPatientView
                ? "Heart Health Trend Overview"
                : "Longitudinal Model Probability Overview"
            }
            subtitle={
              isPatientView
                ? `Score progression across the ${pageTrendPoints.length} assessments on this page`
                : `Ordered from earlier to most recent across the ${pageTrendPoints.length} evaluations on this page`
            }
            formatDate={formatDateTime}
            metricMode="range"
            className="history-trend-wrap"
            ariaLabel="Longitudinal assessment trend across current page"
          />
        )}

        <section className="history-records">
          <div className="history-records-header">
            <h2 className="hg-tabular">
              Saved Assessments (Page {currentPage} of {totalPages})
            </h2>
            <button
              type="button"
              className="btn-toggle-parameters history-refresh-btn"
              onClick={() => fetchCvdPage(cvdOffset)}
              disabled={cvdLoading}
            >
              <RefreshCw size={15} aria-hidden="true" />
              <span>{cvdLoading ? "Refreshing..." : "Refresh"}</span>
            </button>
          </div>

          {cvdError && (
            <Alert variant="error" className="history-inline-alert">
              {cvdError}
            </Alert>
          )}

          {cvdLoading ? (
            <div role="status" aria-live="polite">
              <span className="sr-only">Loading assessment history...</span>
              <SkeletonGroup>
                {[1, 2, 3].map((row) => (
                  <div key={row} className="history-skeleton-card">
                    <Skeleton variant="heading" width="40%" />
                    <Skeleton width="72%" />
                    <Skeleton width="55%" />
                  </div>
                ))}
              </SkeletonGroup>
            </div>
          ) : cvdItems.length === 0 ? (
            <EmptyState
              compact
              icon={Activity}
              title="No Saved Assessments Yet"
              description="Submit an assessment while signed in to save results to your personal account history."
              action={
                <Link to="/assessment" className="hg-btn hg-btn--primary hg-btn--md">
                  Start Assessment
                  <ArrowRight size={16} aria-hidden="true" />
                </Link>
              }
            />
          ) : (
            <div className="history-list">
              {cvdItems.map((item) => {
                const isExpanded = Boolean(expandedCvdIds[item.id]);
                const detail = cvdDetailsById[item.id];
                const isLoadingDetail = Boolean(cvdDetailLoading[item.id]);
                const detailErr = cvdDetailError[item.id];
                const isElevated = item.predicted_class === 1;
                const probPct = (
                  Number(item.prediction_probability || 0) * 100
                ).toFixed(2);
                const threshPct = (
                  Number(item.threshold ?? 0.5) * 100
                ).toFixed(0);
                const activeFlags = summarizeQualityFlags(item.quality_flags);
                const riskFactors = derivePatientRiskFactors(detail);

                return (
                  <article key={item.id} className="history-item-card">
                    <div className="history-item-header">
                      <div>
                        <h3 className="hg-tabular">
                          {isPatientView
                            ? "Heart Health Assessment"
                            : `Evaluation Record #${item.id}`}
                        </h3>
                        <p className="history-item-date hg-tabular">
                          {formatDateTime(item.created_at)}
                        </p>
                      </div>

                      <Badge
                        variant={isElevated ? "error" : "success"}
                        size="md"
                        dot
                        tabular
                      >
                        {isPatientView
                          ? isElevated
                            ? "Higher Risk Pattern"
                            : "Lower Risk Pattern"
                          : isElevated
                            ? "Predicted Class 1 · Elevated Pattern"
                            : "Predicted Class 0 · Reference Pattern"}
                      </Badge>
                    </div>

                    {isPatientView ? (
                      <div className="patient-health-summary-block">
                        <p className="patient-plain-explanation">
                          {isElevated
                            ? "This assessment noted patterns associated with elevated cardiovascular risk. Discussing your readings with a qualified doctor is recommended."
                            : "This assessment suggests lower cardiovascular risk patterns based on the measurements provided. Keep maintaining heart-healthy daily habits."}
                        </p>

                        {detail && (
                          <div className="patient-factors-group">
                            <span className="factors-label">Key Health Factors</span>
                            <div className="factors-tag-list">
                              {riskFactors.length > 0 ? (
                                riskFactors.map((factor) => (
                                  <Badge key={factor} variant="warning" size="sm">
                                    {factor}
                                  </Badge>
                                ))
                              ) : (
                                <Badge variant="success" size="sm">
                                  No major modifiable risk flags noted
                                </Badge>
                              )}
                            </div>
                          </div>
                        )}

                        <div className="patient-next-step-line">
                          <strong>Next step:</strong>{" "}
                          {isElevated
                            ? "Schedule a routine checkup to review blood pressure, cholesterol, and glucose readings."
                            : "Continue regular physical activity, balanced nutrition, and periodic checkups."}
                        </div>
                      </div>
                    ) : (
                      <div className="developer-meta-summary">
                        <div className="history-params-grid hg-tabular">
                          <div className="history-param-cell">
                            <span className="param-label">Model Architecture &amp; Version</span>
                            <span className="param-value hg-mono">
                              {item.model_name || "default"}
                              {item.model_version ? ` · v${item.model_version}` : ""}
                            </span>
                          </div>
                          <div className="history-param-cell">
                            <span className="param-label">Probability / Threshold</span>
                            <span className="param-value">
                              {probPct}% (Threshold {threshPct}%)
                            </span>
                          </div>
                          <div className="history-param-cell">
                            <span className="param-label">Measurement Validation Audit</span>
                            <span className="param-value">
                              {activeFlags.length > 0
                                ? `${activeFlags.length} flag(s): ${activeFlags.join(", ")}`
                                : "All inputs clean"}
                            </span>
                          </div>
                          <div className="history-param-cell">
                            <span className="param-label">Artifact SHA-256</span>
                            <span className="param-value hg-mono">
                              {item.model_sha256
                                ? `${item.model_sha256.slice(0, 16)}...`
                                : "Not recorded"}
                            </span>
                          </div>
                        </div>
                      </div>
                    )}

                    <div className="history-item-footer">
                      <div className="footer-action-left">
                        <button
                          type="button"
                          className="btn-view-full-report"
                          onClick={() => handleOpenCvdReport(item.id)}
                          disabled={openingReportId === item.id}
                        >
                          <FileText size={15} />
                          <span>
                            {openingReportId === item.id
                              ? "Loading Report..."
                              : "View Full Report"}
                          </span>
                        </button>

                        <button
                          type="button"
                          className="btn-toggle-parameters"
                          onClick={() => handleToggleCvdExpand(item.id)}
                        >
                          {isExpanded ? (
                            <>
                              <ChevronUp size={15} />
                              <span>
                                {isPatientView ? "Hide Details" : "Hide Diagnostics"}
                              </span>
                            </>
                          ) : (
                            <>
                              <ChevronDown size={15} />
                              <span>
                                {isPatientView
                                  ? "Show Health Inputs"
                                  : "Inspect Diagnostics"}
                              </span>
                            </>
                          )}
                        </button>
                      </div>

                      {!isPatientView && (
                        <button
                          type="button"
                          className="btn-copy-raw-json"
                          onClick={() => handleCopyCvdJson(item.id)}
                          disabled={isLoadingDetail}
                        >
                          {copiedIdKey === `cvd-${item.id}` ? (
                            <>
                              <Check size={14} />
                              <span>Copied Detail JSON</span>
                            </>
                          ) : (
                            <>
                              <Copy size={14} />
                              <span>Copy Detail JSON</span>
                            </>
                          )}
                        </button>
                      )}
                    </div>

                    {(detailErr || copyErrorByKey[`cvd-${item.id}`]) && (
                      <Alert variant="error" className="history-item-alert">
                        {detailErr || copyErrorByKey[`cvd-${item.id}`]}
                      </Alert>
                    )}

                    {isExpanded && (
                      <div className="history-expanded-body">
                        {isLoadingDetail ? (
                          <SkeletonGroup>
                            <Skeleton width="44%" height="18px" />
                            <Skeleton width="88%" />
                          </SkeletonGroup>
                        ) : detail ? (
                          isPatientView ? (
                            <div>
                              <h4 className="expanded-section-title">
                                Submitted Health Information
                              </h4>
                              <div className="history-params-grid">
                                <div className="history-param-cell">
                                  <span className="param-label">Age</span>
                                  <span className="param-value">
                                    {detail.age} years
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Gender</span>
                                  <span className="param-value">
                                    {detail.gender === 1 ? "Female" : "Male"}
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Height</span>
                                  <span className="param-value">
                                    {detail.height !== null && detail.height !== undefined
                                      ? `${detail.height} cm`
                                      : "Not recorded"}
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Weight</span>
                                  <span className="param-value">
                                    {detail.weight !== null && detail.weight !== undefined
                                      ? `${detail.weight} kg`
                                      : "Not recorded"}
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Blood Pressure</span>
                                  <span className="param-value">
                                    {detail.ap_hi !== null && detail.ap_lo !== null
                                      ? `${detail.ap_hi} / ${detail.ap_lo} mmHg`
                                      : "Not recorded"}
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Cholesterol</span>
                                  <span className="param-value">
                                    {CHOL_LABELS[detail.cholesterol] || detail.cholesterol}
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Blood Sugar</span>
                                  <span className="param-value">
                                    {GLUC_LABELS[detail.gluc] || detail.gluc}
                                  </span>
                                </div>
                                <div className="history-param-cell">
                                  <span className="param-label">Lifestyle</span>
                                  <span className="param-value">
                                    {detail.smoke ? "Smokes" : "Non-smoker"} ·{" "}
                                    {detail.alco ? "Alcohol" : "No alcohol"} ·{" "}
                                    {detail.active ? "Active" : "Low activity"}
                                  </span>
                                </div>
                              </div>
                            </div>
                          ) : (
                            <div className="dev-diagnostics-sections">
                              {/* 1. Model Metadata & Architecture */}
                              <div className="dev-diag-block">
                                <h4 className="expanded-section-title">
                                  Model Architecture &amp; Metadata
                                </h4>
                                <div className="history-params-grid hg-tabular">
                                  <div className="history-param-cell">
                                    <span className="param-label">Model Architecture / Name</span>
                                    <span className="param-value hg-mono">
                                      {detail.model_name || "N/A"}
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">Model Version</span>
                                    <span className="param-value hg-mono">
                                      {detail.model_version || "N/A"}
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">Model Probability</span>
                                    <span className="param-value">
                                      {(Number(detail.prediction_probability || 0) * 100).toFixed(2)}%
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">Classification Threshold</span>
                                    <span className="param-value">
                                      {(Number(detail.threshold ?? 0.5) * 100).toFixed(0)}%
                                    </span>
                                  </div>
                                  <div className="history-param-cell dev-span-wide">
                                    <span className="param-label">Verified Model SHA-256</span>
                                    <span className="param-value hg-mono dev-break-all">
                                      {detail.model_sha256 || "Not recorded"}
                                    </span>
                                  </div>
                                </div>
                              </div>

                              {/* 2. Measurement Validation & Imputation Audit */}
                              <div className="dev-diag-block">
                                <h4 className="expanded-section-title">
                                  Measurement Validation &amp; Imputation Audit
                                </h4>
                                <div className="dev-flags-wrap">
                                  {Object.entries(detail.quality_flags || {}).length > 0 ? (
                                    Object.entries(detail.quality_flags).map(([flagKey, flagVal]) => (
                                      <Badge
                                        key={flagKey}
                                        variant={flagVal ? "warning" : "neutral"}
                                        size="sm"
                                        dot
                                        title={QUALITY_FLAG_DESCRIPTIONS[flagKey] || flagKey}
                                      >
                                        {flagKey}: {flagVal ? "flagged" : "ok"}
                                      </Badge>
                                    ))
                                  ) : (
                                    <Badge variant="neutral" size="sm">
                                      {activeFlags.length > 0 ? activeFlags.join(", ") : "No quality flags"}
                                    </Badge>
                                  )}
                                </div>
                              </div>

                              {/* 3. Feature Details & Processed Vector */}
                              <div className="dev-diag-block">
                                <h4 className="expanded-section-title">
                                  Raw Inputs &amp; Processed Features
                                </h4>
                                <div className="history-params-grid hg-tabular">
                                  <div className="history-param-cell">
                                    <span className="param-label">age / gender</span>
                                    <span className="param-value hg-mono">
                                      {detail.age} yrs · gender={detail.gender}
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">ap_hi / ap_lo (Raw BP)</span>
                                    <span className="param-value hg-mono">
                                      {detail.ap_hi ?? "imputed"} / {detail.ap_lo ?? "imputed"} mmHg
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">height / weight (Raw)</span>
                                    <span className="param-value hg-mono">
                                      {detail.height ?? "imputed"} cm · {detail.weight ?? "imputed"} kg
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">cholesterol / gluc</span>
                                    <span className="param-value hg-mono">
                                      chol={detail.cholesterol} · gluc={detail.gluc}
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">smoke / alco / active</span>
                                    <span className="param-value hg-mono">
                                      {detail.smoke} / {detail.alco} / {detail.active}
                                    </span>
                                  </div>
                                  <div className="history-param-cell">
                                    <span className="param-label">Processed BMI / PP / MAP</span>
                                    <span className="param-value hg-mono">
                                      {Number.isFinite(detail.features_processed?.bmi)
                                        ? `${Number(detail.features_processed.bmi).toFixed(2)}`
                                        : "n/a"}{" "}
                                      ·{" "}
                                      {Number.isFinite(detail.features_processed?.pulse_pressure)
                                        ? `${Number(detail.features_processed.pulse_pressure).toFixed(1)}`
                                        : "n/a"}{" "}
                                      ·{" "}
                                      {Number.isFinite(detail.features_processed?.map)
                                        ? `${Number(detail.features_processed.map).toFixed(1)}`
                                        : "n/a"}
                                    </span>
                                  </div>
                                </div>
                              </div>

                              {/* 4. Collapsible Raw Payload Reference */}
                              <details className="dev-raw-details">
                                <summary>Raw Response Payload (GET /cvd/assessments/{item.id})</summary>
                                <pre className="developer-json-block">
                                  {JSON.stringify(detail, null, 2)}
                                </pre>
                              </details>
                            </div>
                          )
                        ) : null}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}

          {cvdTotal > PAGE_SIZE && (
            <div className="history-pagination-bar hg-tabular">
              <span className="history-pagination-info">
                Showing {cvdOffset + 1}–
                {Math.min(cvdOffset + cvdItems.length, cvdTotal)} of{" "}
                {cvdTotal} assessments
              </span>

              <div className="history-pagination-actions">
                <button
                  type="button"
                  className="btn-toggle-parameters"
                  onClick={() =>
                    fetchCvdPage(Math.max(0, cvdOffset - PAGE_SIZE))
                  }
                  disabled={cvdOffset === 0 || cvdLoading}
                >
                  <ChevronLeft size={16} aria-hidden="true" />
                  <span>Previous</span>
                </button>
                <button
                  type="button"
                  className="btn-toggle-parameters"
                  onClick={() => fetchCvdPage(cvdOffset + PAGE_SIZE)}
                  disabled={
                    cvdOffset + PAGE_SIZE >= cvdTotal || cvdLoading
                  }
                >
                  <span>Next</span>
                  <ChevronRight size={16} aria-hidden="true" />
                </button>
              </div>
            </div>
          )}
        </section>

        <footer className="history-footer">
          <p>
            HeartGuard AI · Personal Heart Health Assessment History
          </p>
        </footer>
      </main>
    </div>
  );
}
