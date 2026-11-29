import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  HeartPulse,
  Stethoscope,
  LifeBuoy,
  ClipboardCheck,
  Apple,
  Footprints,
  Droplets,
  RotateCcw,
  User,
  Clock,
  Activity,
} from "lucide-react";
import DashboardSidebar from "../DashboardSidebar";
import ProbabilityTrendChart from "../components/ProbabilityTrendChart";
import { getRippleProps } from "../utils/ripple";
import { animateStaggeredEntrance } from "../utils/gsapAnimations";
import {
  Alert,
  Button,
  EmptyState,
  Skeleton,
  SkeletonGroup,
} from "../components/ui";
import {
  CvdApiError,
  clearAuthSession,
  getAuthToken,
  getCurrentAuthPatient,
  getCvdHistory,
} from "../api/cvdClient";
import { updateStoredPatient } from "../api/authSession";
import "./PDashboard.css";

function PDashboard() {
  const navigate = useNavigate();
  const mainRef = useRef(null);

  const [patient, setPatient] = useState(() => {
    try {
      const cached = sessionStorage.getItem("heartcarePatient");
      return cached ? JSON.parse(cached) : null;
    } catch {
      return null;
    }
  });
  const [assessments, setAssessments] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(!patient);
  const [assessmentsLoading, setAssessmentsLoading] = useState(() =>
    Boolean(sessionStorage.getItem("heartcareToken"))
  );
  const [error, setError] = useState("");
  const [assessmentError, setAssessmentError] = useState("");

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    const fetchDashboard = async () => {
      const token = getAuthToken();

      if (!token) {
        navigate("/login", { replace: true });
        return;
      }

      try {
        let patientData;
        try {
          patientData = await getCurrentAuthPatient({ signal: controller.signal });
        } catch (err) {
          if (cancelled || err?.name === "AbortError") return;
          if (err instanceof CvdApiError && err.isAuthError) {
            clearAuthSession({ expectedToken: token });
            navigate("/login", { replace: true });
            return;
          }
          throw err;
        }

        if (cancelled) return;

        setPatient(patientData);
        updateStoredPatient(patientData);

        // Fetch recent saved 70K CVD assessments for this patient.
        try {
          const historyData = await getCvdHistory({
            limit: 5,
            offset: 0,
            signal: controller.signal,
          });
          if (!cancelled) {
            setAssessments(historyData.assessments || []);
            setTotal(historyData.total || 0);
          }
        } catch (err) {
          if (cancelled || err?.name === "AbortError") return;
          if (err instanceof CvdApiError && err.isAuthError) {
            clearAuthSession({ expectedToken: token });
            navigate("/login", { replace: true });
            return;
          }
          if (!cancelled) {
            setAssessmentError(
              err?.message || "Unable to load CVD assessment history."
            );
          }
        } finally {
          if (!cancelled) {
            setAssessmentsLoading(false);
          }
        }
      } catch (err) {
        if (cancelled || err?.name === "AbortError") return;
        setError(
          err?.message || "Something went wrong."
        );
      } finally {
        if (!cancelled) {
          setLoading(false);
          setAssessmentsLoading(false);
        }
      }
    };

    fetchDashboard();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [navigate]);

  const handleLogout = () => {
    clearAuthSession();
    navigate("/login", { replace: true });
  };

  const formatDate = (dateString) => {
    if (!dateString) return "--";

    return new Date(dateString).toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const formatCompactDate = (dateStr) => {
    if (!dateStr) return "--";
    const parsed = new Date(dateStr);
    if (Number.isNaN(parsed.getTime())) return dateStr;
    return parsed.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
    });
  };

  const latestAssessment = assessments[0] || null;

  useEffect(() => {
    if (loading || !mainRef.current) return undefined;
    return animateStaggeredEntrance(
      mainRef.current,
      ".dashboard-service-card, .guidance-card"
    );
  }, [loading]);

  const trendPoints = useMemo(() => {
    if (!assessments || assessments.length < 2) return [];
    return [...assessments]
      .slice(0, 5)
      .reverse()
      .map((item) => ({
        id: item.id,
        pct: Math.min(
          100,
          Math.max(0, Number(item.prediction_probability || 0) * 100)
        ),
        predictedClass: item.predicted_class,
        createdAt: item.created_at,
      }));
  }, [assessments]);

  if (loading) {
    return (
      <div className="dashboard-loading-shell" role="status" aria-live="polite">
        <span className="sr-only">Loading dashboard...</span>
        <div className="dashboard-skeleton-card">
          <SkeletonGroup>
            <Skeleton width="180px" height="20px" />
            <Skeleton variant="heading" width="55%" height="34px" />
            <Skeleton width="78%" />
          </SkeletonGroup>
        </div>
        <div className="dashboard-skeleton-grid">
          {[1, 2, 3].map((item) => (
            <div key={item} className="dashboard-skeleton-card">
              <SkeletonGroup>
                <Skeleton variant="circle" width="44px" height="44px" />
                <Skeleton variant="heading" width="70%" />
                <Skeleton width="92%" />
                <Skeleton width="65%" />
              </SkeletonGroup>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error && !patient) {
    return (
      <div className="dashboard-loading">
        <div className="dashboard-error-shell">
          <Alert
            variant="error"
            title="Unable to Load Dashboard"
            actions={
              <Button
                type="button"
                variant="primary"
                size="sm"
                leftIcon={<RotateCcw size={14} aria-hidden="true" />}
                onClick={() => window.location.reload()}
              >
                Try Again
              </Button>
            }
          >
            {error}
          </Alert>
        </div>
      </div>
    );
  }

  if (!patient) return null;

  return (
    <div className="dashboard-container">
      {/* Unified Sidebar & Mobile Drawer */}
      <DashboardSidebar
        patient={patient}
        onLogout={handleLogout}
        activeKey="/dashboard"
      />

      {/* Main Dashboard Content */}
      <main ref={mainRef} className="dashboard-main">
        {/* Prominent Green-Tinted Profile Hero Card */}
        <header className="dashboard-welcome-hero" aria-label="Welcome Overview">
          <div className="welcome-hero-backdrop" aria-hidden="true">
            <span className="welcome-hero-orb welcome-hero-orb--one" />
            <span className="welcome-hero-orb welcome-hero-orb--two" />
            <svg
              className="welcome-hero-wave"
              viewBox="0 0 600 180"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <circle cx="520" cy="70" r="92" stroke="currentColor" strokeWidth="1" opacity="0.28" />
              <circle cx="520" cy="70" r="56" stroke="currentColor" strokeWidth="1" strokeDasharray="4 6" opacity="0.32" />
              <path
                d="M0 120 C 90 60, 170 160, 260 105 C 340 55, 420 140, 520 75 C 555 52, 580 48, 600 54"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <path
                d="M0 150 C 110 95, 200 175, 300 120 C 390 70, 470 155, 600 95"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                opacity="0.65"
              />
            </svg>
          </div>

          <div className="welcome-hero-content">
            <h1 className="welcome-hero-title">
              Welcome back,{" "}
              <span className="welcome-name">{patient.name || "Patient"}</span>
            </h1>

            {patient.email && (
              <div className="welcome-hero-meta">
                <span className="welcome-meta-text">{patient.email}</span>
              </div>
            )}
          </div>

          <Link
            to="/profile"
            className="welcome-hero-avatar-link"
            title="View & manage your profile and medical records"
            aria-label={`View profile for ${patient.name || "Patient"}`}
            {...getRippleProps()}
          >
            <div className="hero-avatar-circle" aria-hidden="true">
              <User size={21} strokeWidth={2.1} />
            </div>
            <span className="hero-avatar-caption">Profile</span>
          </Link>
        </header>

        {/* Core Healthcare Services */}
        <section className="dashboard-services-section" aria-label="Core Services">
          <div className="section-label-header">
            <h2>Core Services</h2>
          </div>

          <div className="dashboard-services-grid">
            {/* Service 1: Heart Risk Assessment */}
            <Link
              to="/assessment"
              className="dashboard-service-card card-assessment"
              aria-label="Start Heart Risk Assessment"
              {...getRippleProps()}
            >
              <div className="service-card-top">
                <span className="service-icon-inline icon-assessment" aria-hidden="true">
                  <HeartPulse size={20} />
                </span>
              </div>
              <div className="service-card-body">
                <h3>Heart Risk Assessment</h3>
                <p>
                  Evaluate 11 clinical and lifestyle risk parameters.
                </p>
              </div>
              <span className="service-action-hint">
                Start Assessment
              </span>
            </Link>

            {/* Service 2: Find Doctors */}
            <Link
              to="/find-doctors"
              className="dashboard-service-card card-doctors"
              aria-label="Find Doctors"
              {...getRippleProps()}
            >
              <div className="service-card-top">
                <span className="service-icon-inline icon-doctors" aria-hidden="true">
                  <Stethoscope size={20} />
                </span>
              </div>
              <div className="service-card-body">
                <h3>Find Doctors</h3>
                <p>
                  Explore cardiologist profiles and specialist care.
                </p>
              </div>
              <span className="service-action-hint">
                Find Doctors
              </span>
            </Link>

            {/* Service 3: Lifeline */}
            <Link
              to="/heart-resources"
              className="dashboard-service-card card-lifeline"
              aria-label="Open HeartGuard AI Lifeline"
              {...getRippleProps()}
            >
              <div className="service-card-top">
                <span className="service-icon-inline icon-lifeline" aria-hidden="true">
                  <LifeBuoy size={20} />
                </span>
              </div>
              <div className="service-card-body">
                <h3>Lifeline</h3>
                <p>
                  Browse heart medicines, equipment, blood &amp; oxygen references.
                </p>
              </div>
              <span className="service-action-hint">
                Open Lifeline
              </span>
            </Link>
          </div>
        </section>

        {/* Assessment Analytics (Unified Coherent Data Panel) */}
        <section className="dashboard-stats-section" aria-label="Assessment Statistics">
          <div className="section-label-header">
            <h2>Assessment Metrics</h2>
          </div>

          <div className="dashboard-analytics-panel">
            <div className="dashboard-metrics-strip">
              <div className="metric-cell" title="Saved cardiovascular evaluations">
                <div className="metric-label-row">
                  <ClipboardCheck size={14} className="metric-cell-icon" aria-hidden="true" />
                  <span className="stat-label">Assessments</span>
                </div>
                {assessmentsLoading ? (
                  <Skeleton width="52px" height="26px" className="stat-skeleton-val" />
                ) : (
                  <div className="stat-value hg-tabular">
                    {assessmentError ? "--" : total}
                  </div>
                )}
              </div>

              <div
                className="metric-cell"
                title={
                  latestAssessment
                    ? `Estimated cardiovascular score: ${(Number(latestAssessment.prediction_probability || 0) * 100).toFixed(2)}%`
                    : "Most recent assessment outcome"
                }
              >
                <div className="metric-label-row">
                  <Activity size={14} className="metric-cell-icon" aria-hidden="true" />
                  <span className="stat-label">Latest Result</span>
                </div>
                {assessmentsLoading ? (
                  <Skeleton width="76px" height="26px" className="stat-skeleton-val" />
                ) : (
                  <div
                    className={`stat-value hg-tabular ${
                      latestAssessment
                        ? latestAssessment.predicted_class === 1
                          ? "result-positive"
                          : "result-negative"
                        : ""
                    }`}
                  >
                    {assessmentError
                      ? "--"
                      : latestAssessment
                        ? latestAssessment.predicted_class === 1
                          ? "Elevated"
                          : "Low Risk"
                        : "--"}
                  </div>
                )}
              </div>

              <div
                className="metric-cell"
                title={latestAssessment ? formatDate(latestAssessment.created_at) : "Most recent evaluation date"}
              >
                <div className="metric-label-row">
                  <Clock size={14} className="metric-cell-icon" aria-hidden="true" />
                  <span className="stat-label">Last Check</span>
                </div>
                {assessmentsLoading ? (
                  <Skeleton width="84px" height="26px" className="stat-skeleton-val" />
                ) : (
                  <div className="stat-value stat-value-date hg-tabular">
                    {assessmentError
                      ? "--"
                      : latestAssessment
                        ? formatCompactDate(latestAssessment.created_at)
                        : "--"}
                  </div>
                )}
              </div>
            </div>

            {!assessmentsLoading && !assessmentError && trendPoints.length >= 2 && (
              <ProbabilityTrendChart
                points={trendPoints}
                title="Recent Assessment Trend"
                subtitle={`Estimated risk trajectory across your last ${trendPoints.length} assessments`}
                formatDate={formatDate}
                metricMode="delta"
                ariaLabel="Recent heart assessment trend"
              />
            )}
          </div>
        </section>

        {/* Recent Assessments List (Open Section + Clean Single List Panel) */}
        <section className="dashboard-open-section" aria-label="Recent Assessments">
          <div className="section-heading">
            <div>
              <h2>Recent Assessments</h2>
              <p className="section-subtext">Saved cardiovascular evaluations stored in your account</p>
            </div>
            <Link to="/history" className="view-all-link">
              View All History
            </Link>
          </div>

          {assessmentsLoading && (
            <div className="recent-assessments-panel">
              {[1, 2, 3].map((row) => (
                <div key={row} className="recent-assessment-skeleton">
                  <SkeletonGroup>
                    <Skeleton width="42%" height="18px" />
                    <Skeleton width="68%" height="14px" />
                  </SkeletonGroup>
                </div>
              ))}
            </div>
          )}

          {!assessmentsLoading && assessmentError && (
            <Alert
              variant="error"
              title="Unable to Load Assessments"
              actions={
                <Link to="/history" className="hg-btn hg-btn--outline hg-btn--sm">
                  Open Assessment History
                </Link>
              }
            >
              {assessmentError}
            </Alert>
          )}

          {!assessmentsLoading && !assessmentError && assessments.length === 0 && (
            <EmptyState
              compact
              icon={ClipboardCheck}
              title="No Assessments Yet"
              description="Your completed and saved cardiovascular evaluations will appear here once submitted."
              action={
                <Link to="/assessment" className="hg-btn hg-btn--primary hg-btn--md">
                  Take Your First Assessment
                </Link>
              }
            />
          )}

          {!assessmentsLoading && !assessmentError && assessments.length > 0 && (
            <div className="recent-assessments-list">
              {assessments.map((assessment) => {
                const probPct = (Number(assessment.prediction_probability || 0) * 100).toFixed(2);
                const isClassOne = assessment.predicted_class === 1;
                return (
                  <Link
                    key={assessment.id}
                    to={`/result?id=${encodeURIComponent(assessment.id)}`}
                    className="recent-assessment-item"
                  >
                    <div className="recent-assessment-top">
                      <span className="recent-assessment-id hg-tabular">
                        Heart Assessment #{assessment.id}
                      </span>

                      <span
                        className={`recent-assessment-badge ${
                          isClassOne ? "badge-high-risk" : "badge-low-risk"
                        }`}
                      >
                        {isClassOne ? "Elevated Risk" : "Lower Risk"}
                      </span>
                    </div>

                    <div className="recent-assessment-meta hg-tabular">
                      <span>{formatDate(assessment.created_at)}</span>
                      <span className="model-score-chip">
                        Estimated score: {probPct}%
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>

        {/* Heart Health Guidance — Three Distinct Editorial Cards */}
        <section className="dashboard-open-section" aria-label="Heart Health Tips">
          <div className="section-heading">
            <div>
              <h2>Heart Health Guidance</h2>
              <p className="section-subtext">Practical daily habits for lifelong cardiovascular wellness</p>
            </div>
            <Link to="/health-awareness" className="view-all-link">
              Explore Education
            </Link>
          </div>

          <div className="guidance-editorial-grid">
            <Link
              to="/health-awareness"
              className="guidance-card guidance-card--nutrition"
              title="Learn about heart-healthy nutrition"
              aria-label="Eat Healthy - Learn more in Health Awareness"
              {...getRippleProps()}
            >
              <div className="guidance-card-head">
                <span className="guidance-icon-badge" aria-hidden="true">
                  <Apple size={19} />
                </span>
                <span className="guidance-tag">Daily Nutrition</span>
              </div>
              <div className="guidance-card-body">
                <h3>Eat Heart-Healthy</h3>
                <p>
                  Choose balanced meals rich in fiber, leafy greens, and healthy fats while keeping sodium intake measured.
                </p>
              </div>
              <span className="guidance-card-cta">Read nutrition guide</span>
            </Link>

            <Link
              to="/health-awareness"
              className="guidance-card guidance-card--activity"
              title="Learn about cardiovascular physical activity"
              aria-label="Stay Active - Learn more in Health Awareness"
              {...getRippleProps()}
            >
              <div className="guidance-card-head">
                <span className="guidance-icon-badge" aria-hidden="true">
                  <Footprints size={19} />
                </span>
                <span className="guidance-tag">Movement</span>
              </div>
              <div className="guidance-card-body">
                <h3>Stay Active</h3>
                <p>
                  Aim for 30 minutes of moderate aerobic activity daily to strengthen heart muscle and steady resting pulse.
                </p>
              </div>
              <span className="guidance-card-cta">Read exercise guide</span>
            </Link>

            <Link
              to="/health-awareness"
              className="guidance-card guidance-card--hydration"
              title="Learn about hydration and cardiovascular health"
              aria-label="Stay Hydrated - Learn more in Health Awareness"
              {...getRippleProps()}
            >
              <div className="guidance-card-head">
                <span className="guidance-icon-badge" aria-hidden="true">
                  <Droplets size={19} />
                </span>
                <span className="guidance-tag">Fluid Balance</span>
              </div>
              <div className="guidance-card-body">
                <h3>Maintain Hydration</h3>
                <p>
                  Keep regular water intake across the day to support healthy circulation and reduce cardiovascular strain.
                </p>
              </div>
              <span className="guidance-card-cta">Read hydration guide</span>
            </Link>
          </div>
        </section>

        {/* Dashboard Footer */}
        <footer className="dashboard-footer">
          © 2026 HeartGuard AI | Your Health, Our Priority
        </footer>
      </main>
    </div>
  );
}

export default PDashboard;
