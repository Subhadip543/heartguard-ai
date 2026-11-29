import { useEffect } from "react";

const DEFAULT_TITLE = "HeartGuard AI | Cardiovascular Intelligence Platform";
const DEFAULT_DESCRIPTION =
  "HeartGuard AI — Clinical cardiovascular risk assessment powered by calibrated ML, longitudinal tracking, and live emergency hospital discovery.";

export const ROUTE_META = {
  "/": {
    title: DEFAULT_TITLE,
    description: DEFAULT_DESCRIPTION,
  },
  "/login": {
    title: "Sign In | HeartGuard AI",
    description: "Sign in to access your HeartGuard AI cardiovascular dashboard and saved assessments.",
  },
  "/register": {
    title: "Create Account | HeartGuard AI",
    description: "Create a HeartGuard AI patient account to track cardiovascular assessments over time.",
  },
  "/forgot-password": {
    title: "Reset Password | HeartGuard AI",
    description: "Request a secure password reset token for your HeartGuard AI account.",
  },
  "/reset-password": {
    title: "Set New Password | HeartGuard AI",
    description: "Verify your reset token and set a new HeartGuard AI account password.",
  },
  "/dashboard": {
    title: "Patient Dashboard | HeartGuard AI",
    description: "Overview of recent cardiovascular risk assessments, telemetry metrics, and clinical actions.",
  },
  "/assessment": {
    title: "Heart Health Assessment | HeartGuard AI",
    description: "Cardiovascular health screening across demographics, body measurements, blood pressure, and lifestyle.",
  },
  "/result": {
    title: "Assessment Report | HeartGuard AI",
    description: "Detailed cardiovascular risk probability, derived clinical metrics, quality checks, and medical PDF export.",
  },
  "/history": {
    title: "Assessment History | HeartGuard AI",
    description: "Review your saved cardiovascular assessment records and archived history.",
  },
  "/profile": {
    title: "Patient Profile | HeartGuard AI",
    description: "Manage clinical baseline measurements, conditions, medications, and emergency contacts.",
  },
  "/emergency": {
    title: "Emergency Care & Hospital Locator | HeartGuard AI",
    description: "Immediate emergency dispatch numbers and live nearby hospital locator powered by OpenStreetMap and Leaflet.",
  },
  "/heart-assistant": {
    title: "AI Heart Assistant | HeartGuard AI",
    description: "Multilingual Gemini-powered cardiovascular guidance in English, Hindi, and Bengali.",
  },
  "/health-awareness": {
    title: "Heart Health Education & Anatomy | HeartGuard AI",
    description: "Evidence-informed cardiac education and interactive heart chamber anatomy explorer.",
  },
  "/find-doctors": {
    title: "Specialist Directory (Preview) | HeartGuard AI",
    description: "Frontend specialist consultation and appointment scheduling demonstration.",
  },
  "/heart-resources": {
    title: "HeartGuard AI Lifeline | HeartGuard AI",
    description: "Cardiovascular medication references, emergency supply directories, and helpline guidance.",
  },
  "/live-health": {
    title: "Live Telemetry Monitor (Simulated) | HeartGuard AI",
    description: "Simulated wearable heart-rate and waveform telemetry preview.",
  },
  "/doctor-dashboard": {
    title: "Clinician Queue (Preview) | HeartGuard AI",
    description: "Frontend clinician appointment queue demonstration.",
  },
  "/gemini-test": {
    title: "Legacy API Diagnostic | HeartGuard AI",
    description: "Legacy diagnostic utility route.",
  },
};

function updateMetaTag(selector, content) {
  const el = document.querySelector(selector);
  if (el && content) {
    el.setAttribute("content", content);
  }
}

export function setPageMeta({ title, description } = {}) {
  const nextTitle = title || DEFAULT_TITLE;
  const nextDescription = description || DEFAULT_DESCRIPTION;

  document.title = nextTitle;
  updateMetaTag('meta[name="description"]', nextDescription);
  updateMetaTag('meta[property="og:title"]', nextTitle);
  updateMetaTag('meta[property="og:description"]', nextDescription);
  updateMetaTag('meta[name="twitter:title"]', nextTitle);
  updateMetaTag('meta[name="twitter:description"]', nextDescription);
}

export function usePageMeta(meta) {
  const title = meta?.title;
  const description = meta?.description;

  useEffect(() => {
    setPageMeta({ title, description });
  }, [title, description]);
}
