/**
 * Centralized reactive authentication session store backed by sessionStorage.
 *
 * Keeps sessionStorage ("heartcareToken", "heartcarePatient") as the canonical
 * per-session contract while ensuring all mounted navigation shells, public pages,
 * and route guards observe consistent auth state across SPA navigation, reloads,
 * and browser back/forward transitions.
 */

const TOKEN_KEY = "heartcareToken";
const PATIENT_KEY = "heartcarePatient";
const LEGACY_FLAG_KEY = "heartcareLoggedIn";
const AUTH_EVENT_NAME = "heartguard-auth-changed";

const listeners = new Set();
let listenersInitialized = false;

function decodeJwtPayload(token) {
  if (!token || typeof token !== "string") return null;
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  try {
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
    return JSON.parse(atob(padded));
  } catch {
    return null;
  }
}

export function isJwtExpired(token, skewMs = 0) {
  const payload = decodeJwtPayload(token);
  if (!payload || typeof payload.exp !== "number") {
    return false;
  }
  return Date.now() + skewMs >= payload.exp * 1000;
}

function parseStoredPatient(raw) {
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function readSnapshotFromStorage() {
  try {
    const rawToken = sessionStorage.getItem(TOKEN_KEY);
    if (!rawToken) {
      return { token: null, patient: null, isAuthenticated: false };
    }
    if (isJwtExpired(rawToken)) {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(PATIENT_KEY);
      sessionStorage.removeItem(LEGACY_FLAG_KEY);
      return { token: null, patient: null, isAuthenticated: false };
    }
    const rawPatient = sessionStorage.getItem(PATIENT_KEY);
    const patient = parseStoredPatient(rawPatient);
    return {
      token: rawToken,
      patient,
      isAuthenticated: true,
    };
  } catch {
    return { token: null, patient: null, isAuthenticated: false };
  }
}

let cachedToken = null;
let cachedPatientJson = null;
let snapshot = Object.freeze({ token: null, patient: null, isAuthenticated: false });

function syncSnapshot() {
  let rawToken;
  let rawPatient;
  try {
    rawToken = sessionStorage.getItem(TOKEN_KEY);
    if (rawToken && isJwtExpired(rawToken)) {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(PATIENT_KEY);
      sessionStorage.removeItem(LEGACY_FLAG_KEY);
      rawToken = null;
      rawPatient = null;
    } else if (rawToken) {
      rawPatient = sessionStorage.getItem(PATIENT_KEY);
    } else {
      rawPatient = null;
    }
  } catch {
    rawToken = null;
    rawPatient = null;
  }

  const nextToken = rawToken || null;
  const nextPatientJson = nextToken ? rawPatient || null : null;

  if (nextToken === cachedToken && nextPatientJson === cachedPatientJson) {
    return false;
  }

  cachedToken = nextToken;
  cachedPatientJson = nextPatientJson;
  snapshot = Object.freeze({
    token: nextToken,
    patient: nextToken ? parseStoredPatient(nextPatientJson) : null,
    isAuthenticated: Boolean(nextToken),
  });
  return true;
}

// Initialize snapshot once on module load
syncSnapshot();

function notifyListeners() {
  syncSnapshot();
  listeners.forEach((listener) => {
    try {
      listener();
    } catch {
      // Ignore individual listener errors
    }
  });
}

function ensureGlobalSyncListeners() {
  if (listenersInitialized || typeof window === "undefined") return;
  listenersInitialized = true;

  const onSync = () => {
    if (syncSnapshot()) {
      listeners.forEach((listener) => {
        try {
          listener();
        } catch {
          // Ignore individual listener errors
        }
      });
    }
  };

  window.addEventListener(AUTH_EVENT_NAME, onSync);
  window.addEventListener("storage", onSync);
  window.addEventListener("focus", onSync);
  window.addEventListener("pageshow", onSync);
  window.addEventListener("popstate", onSync);
}

export function getAuthSnapshot() {
  syncSnapshot();
  return snapshot;
}

export function getAuthToken() {
  const current = readSnapshotFromStorage();
  return current.token;
}

export function setAuthSession(token, patient) {
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_KEY, token);
    }
    if (patient !== undefined) {
      sessionStorage.setItem(PATIENT_KEY, JSON.stringify(patient));
    }
  } catch {
    // Ignore storage quota / privacy mode failures
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(AUTH_EVENT_NAME));
  }
  notifyListeners();
}

export function updateStoredPatient(patient) {
  try {
    if (patient !== undefined && patient !== null) {
      sessionStorage.setItem(PATIENT_KEY, JSON.stringify(patient));
    }
  } catch {
    // Ignore storage failures
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(AUTH_EVENT_NAME));
  }
  notifyListeners();
}

/**
 * Clears sessionStorage auth keys.
 * When expectedToken is supplied (e.g., on async 401), only clears if the current
 * active token matches the failed request's token — preventing stale requests from
 * clearing a newer session after rapid login/navigation.
 */
export function clearAuthSession({ expectedToken = null } = {}) {
  try {
    const activeToken = sessionStorage.getItem(TOKEN_KEY);
    if (expectedToken && activeToken && activeToken !== expectedToken) {
      return false;
    }
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(PATIENT_KEY);
    sessionStorage.removeItem(LEGACY_FLAG_KEY);
  } catch {
    // Ignore storage errors
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(AUTH_EVENT_NAME));
  }
  notifyListeners();
  return true;
}

export function subscribeAuthSession(listener) {
  ensureGlobalSyncListeners();
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
