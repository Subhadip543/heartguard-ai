import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Link, useLocation } from "react-router-dom";

// Theme and Settings imports
import ThemeProvider from "./context/ThemeProvider";
import ThemeToggle from "./context/ThemeToggle";
import SettingsPanel from "./SettingsPanel";
import MobileAppShell from "./components/MobileAppShell";
import BackendConnectionNotice from "./components/BackendConnectionNotice";
import { ProtectedRoute, PublicOnlyAuthRoute } from "./components/ProtectedRoute";
import { Skeleton, SkeletonGroup } from "./components/ui";
import { ROUTE_META, usePageMeta } from "./utils/usePageMeta";

// Route-level code splitting for faster initial load
const Home = lazy(() => import("./Pages/Home"));
const Login = lazy(() => import("./Pages/Login"));
const Registration = lazy(() => import("./Pages/Registration"));
const PDashboard = lazy(() => import("./Pages/PDashboard"));
const HeartAssessment = lazy(() => import("./Pages/HeartAssessment"));
const History = lazy(() => import("./Pages/History"));
const Profile = lazy(() => import("./Pages/Profile"));
const AssessmentResult = lazy(() => import("./Pages/AssessmentResult"));
const Emergency = lazy(() => import("./Emergency"));
const HealthAwareness = lazy(() => import("./Pages/HealthAwareness"));
const GeminiTest = lazy(() => import("./GeminiTest"));

// Doctor and healthcare tools
const DoctorDashboard = lazy(() => import("./DoctorDashboard"));
const FindDoctors = lazy(() => import("./FindDoctors.jsx"));
const HeartAssistant = lazy(() => import("./HeartAssistant"));
const HeartResources = lazy(() => import("./HeartResources"));
const ForgotPassword = lazy(() => import("./Pages/ForgotPassword"));
const ResetPassword = lazy(() => import("./Pages/ResetPassword"));
const LiveHealthMonitoring = lazy(() => import("./Pages/LiveHealthMonitoring"));

function RouteMetaObserver() {
  const { pathname } = useLocation();
  const matchedMeta = ROUTE_META[pathname] || {
    title: "Page Not Found | HeartGuard AI",
    description: "The requested HeartGuard AI route could not be found.",
  };

  usePageMeta(matchedMeta);
  return null;
}

function RouteLoadingFallback() {
  return (
    <div
      className="hg-route-fallback"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <div className="hg-route-fallback__card">
        <div className="hg-route-fallback__header">
          <span className="hg-route-fallback__pulse" aria-hidden="true" />
          <span>Loading HeartGuard AI view…</span>
        </div>
        <SkeletonGroup>
          <Skeleton variant="heading" />
          <Skeleton variant="line" width="90%" />
          <Skeleton variant="line" width="72%" />
          <Skeleton variant="card" />
        </SkeletonGroup>
      </div>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <RouteMetaObserver />

        {/* Mobile App Shell (<= 767px top bar, account menu & fixed bottom nav) */}
        <MobileAppShell />

        {/* Non-blocking backend warm-up / cold-start connection indicator */}
        <BackendConnectionNotice />

        {/* Desktop/Tablet Theme Toggle & Settings Drawer Trigger */}
        <ThemeToggle />
        <div className="global-settings-anchor">
          <SettingsPanel />
        </div>

        <Suspense fallback={<RouteLoadingFallback />}>
          <Routes>
            {/* Home Page */}
            <Route path="/" element={<Home />} />

            {/* Authentication */}
            <Route path="/login" element={<PublicOnlyAuthRoute><Login /></PublicOnlyAuthRoute>} />
            <Route path="/register" element={<PublicOnlyAuthRoute><Registration /></PublicOnlyAuthRoute>} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />

            {/* Patient Pages */}
            <Route path="/dashboard" element={<ProtectedRoute><PDashboard /></ProtectedRoute>} />
            <Route path="/assessment" element={<HeartAssessment />} />
            <Route path="/history" element={<ProtectedRoute><History /></ProtectedRoute>} />
            <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />

            {/* Assessment Results */}
            <Route path="/result" element={<AssessmentResult />} />

            {/* Emergency Assistance */}
            <Route path="/emergency" element={<Emergency />} />

            {/* Health Awareness & Education */}
            <Route
              path="/health-awareness"
              element={<HealthAwareness />}
            />

            {/* Healthcare Lifeline & Monitoring */}
            <Route
              path="/heart-resources"
              element={<ProtectedRoute><HeartResources /></ProtectedRoute>}
            />
            <Route
              path="/live-health"
              element={<ProtectedRoute><LiveHealthMonitoring /></ProtectedRoute>}
            />

            {/* AI Heart Assistant */}
            <Route
              path="/heart-assistant"
              element={<HeartAssistant />}
            />

            {/* Doctor Dashboard */}
            <Route
              path="/doctor-dashboard"
              element={<DoctorDashboard />}
            />

            {/* Find Doctors and Book Appointment */}
            <Route
              path="/find-doctors"
              element={<ProtectedRoute><FindDoctors /></ProtectedRoute>}
            />

            {/* Gemini API Test */}
            <Route path="/gemini-test" element={<GeminiTest />} />

            {/* Page Not Found */}
            <Route
              path="*"
              element={
                <div style={{ padding: "50px", textAlign: "center", color: "var(--text)" }}>
                  <h1>404</h1>
                  <h2>Page Not Found</h2>
                  <Link to="/" style={{ color: "var(--accent-primary, var(--primary))", textDecoration: "underline" }}>Go to Home</Link>
                </div>
              }
            />
          </Routes>
        </Suspense>
      </ThemeProvider>
    </BrowserRouter>
  );
}

export default App;
