/**
 * Centralized API client for HeartGuard AI endpoints.
 *
 * Security & correctness guarantees:
 * - Never logs health inputs, predictions, JWT tokens, or sensitive payloads.
 * - Coordinates with centralized backendHealth availability state before requests.
 * - Uses AbortController timeouts and NEVER automatically retries POST/PATCH/PUT/DELETE.
 * - Only safe idempotent GET requests may perform a single recovery retry on transient
 *   gateway/network cold-start failures (502/503/504/network).
 * - Clears sessionStorage auth keys automatically on HTTP 401 for protected calls.
 */

import {
  clearAuthSession as clearSessionStore,
  getAuthToken as readAuthToken,
} from "./authSession";
import {
  BACKEND_MESSAGES,
  BackendStatus,
  ensureBackendAvailable,
  getBackendHealthSnapshot,
  markBackendConnected,
  markBackendSuspectedCold,
  resolveApiUrl,
} from "./backendHealth";

const DEFAULT_TIMEOUT_MS = 60000;
const GATEWAY_COLD_STATUSES = new Set([502, 503, 504]);

export class CvdApiError extends Error {
  constructor(
    message,
    { status = 0, isAuthError = false, isTimeout = false, isUnavailable = false } = {}
  ) {
    super(message);
    this.name = "CvdApiError";
    this.status = status;
    this.isAuthError = isAuthError;
    this.isTimeout = isTimeout;
    this.isUnavailable = isUnavailable;
  }
}

export function getAuthToken() {
  return readAuthToken();
}

export function clearAuthSession(options) {
  return clearSessionStore(options);
}

function parseErrorDetail(data, fallback) {
  if (!data || data.detail == null) {
    return fallback;
  }
  if (typeof data.detail === "string") {
    return data.detail;
  }
  if (Array.isArray(data.detail)) {
    const messages = data.detail
      .map((item) => {
        if (!item) return "";
        const loc = Array.isArray(item.loc)
          ? item.loc.filter((part) => part !== "body").join(".")
          : "";
        return loc ? `${loc}: ${item.msg}` : item.msg || "";
      })
      .filter(Boolean);
    return messages.length > 0 ? messages.join("; ") : fallback;
  }
  return fallback;
}

export async function requestJson(
  url,
  {
    method = "GET",
    body = null,
    requireAuth = false,
    clearOn401 = true,
    signal: externalSignal = null,
    timeoutMs = DEFAULT_TIMEOUT_MS,
    timeoutMessage,
    waitForBackend = true,
    allowRetryFromUnavailable = true,
    _attempt = 0,
  } = {}
) {
  const upperMethod = String(method).toUpperCase();
  const isSafeIdempotentGet = upperMethod === "GET" || upperMethod === "HEAD";

  const headers = {};
  if (body !== null) {
    headers["Content-Type"] = "application/json";
  }

  let tokenAtDispatch = null;
  if (requireAuth) {
    tokenAtDispatch = getAuthToken();
    if (!tokenAtDispatch) {
      throw new CvdApiError("Authentication required. Please log in to continue.", {
        status: 401,
        isAuthError: true,
      });
    }
    headers.Authorization = `Bearer ${tokenAtDispatch}`;
  }

  if (waitForBackend && _attempt === 0) {
    const { status } = getBackendHealthSnapshot();
    if (status !== BackendStatus.CONNECTED) {
      const readiness = await ensureBackendAvailable({ allowRetryFromUnavailable });
      if (externalSignal?.aborted) {
        throw new DOMException("The operation was aborted.", "AbortError");
      }
      if (!readiness.ok) {
        throw new CvdApiError(BACKEND_MESSAGES.unavailableDescription, {
          status: readiness.statusCode || 503,
          isUnavailable: true,
        });
      }
    }
  }

  const controller = new AbortController();
  let abortedByExternalSignal = false;
  const onExternalAbort = () => {
    abortedByExternalSignal = true;
    controller.abort();
  };
  if (externalSignal) {
    if (externalSignal.aborted) {
      throw new DOMException("The operation was aborted.", "AbortError");
    }
    externalSignal.addEventListener("abort", onExternalAbort, { once: true });
  }
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let response;
  try {
    response = await fetch(resolveApiUrl(url), {
      method: upperMethod,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timeoutId);
    if (externalSignal) externalSignal.removeEventListener("abort", onExternalAbort);

    if (abortedByExternalSignal || externalSignal?.aborted) {
      throw err;
    }

    if (err && err.name === "AbortError") {
      throw new CvdApiError(
        timeoutMessage ||
          "The request timed out while waiting for the server. Please try again.",
        { isTimeout: true }
      );
    }

    // Only safe idempotent GETs may wait for backend recovery and retry once;
    // POST/PATCH/PUT/DELETE are NEVER replayed automatically.
    if (isSafeIdempotentGet && _attempt === 0) {
      const recovery = await markBackendSuspectedCold();
      if (externalSignal?.aborted) {
        throw new DOMException("The operation was aborted.", "AbortError");
      }
      if (recovery.ok) {
        return requestJson(url, {
          method: upperMethod,
          body,
          requireAuth,
          clearOn401,
          signal: externalSignal,
          timeoutMs,
          timeoutMessage,
          waitForBackend: false,
          _attempt: 1,
        });
      }
      throw new CvdApiError(BACKEND_MESSAGES.unavailableDescription, {
        status: 503,
        isUnavailable: true,
      });
    }

    throw new CvdApiError(
      "Unable to reach the HeartGuard AI server. Please check your connection and try again.",
      { isUnavailable: true }
    );
  } finally {
    clearTimeout(timeoutId);
    if (externalSignal) externalSignal.removeEventListener("abort", onExternalAbort);
  }

  if (response.ok) {
    markBackendConnected(response.status);
    return response.json().catch(() => ({}));
  }

  // Only safe idempotent GETs may retry once after 502/503/504 gateway wake failures.
  if (isSafeIdempotentGet && GATEWAY_COLD_STATUSES.has(response.status) && _attempt === 0) {
    const recovery = await markBackendSuspectedCold();
    if (externalSignal?.aborted) {
      throw new DOMException("The operation was aborted.", "AbortError");
    }
    if (recovery.ok) {
      return requestJson(url, {
        method: upperMethod,
        body,
        requireAuth,
        clearOn401,
        signal: externalSignal,
        timeoutMs,
        timeoutMessage,
        waitForBackend: false,
        _attempt: 1,
      });
    }
    throw new CvdApiError(BACKEND_MESSAGES.unavailableDescription, {
      status: response.status,
      isUnavailable: true,
    });
  }

  const data = await response.json().catch(() => ({}));

  // Any non-gateway response confirms the API process handled the request.
  if (!GATEWAY_COLD_STATUSES.has(response.status)) {
    markBackendConnected(response.status);
  }

  if (response.status === 401) {
    if (requireAuth) {
      if (clearOn401) {
        clearAuthSession({ expectedToken: tokenAtDispatch });
      }
      throw new CvdApiError(
        "Your session has expired or authentication is invalid. Please log in again.",
        { status: 401, isAuthError: true }
      );
    }
    throw new CvdApiError(
      parseErrorDetail(data, "Login failed. Please check your credentials."),
      { status: 401, isAuthError: true }
    );
  }

  if (response.status === 404) {
    throw new CvdApiError(
      parseErrorDetail(data, "Requested resource not found."),
      { status: 404 }
    );
  }

  if (response.status === 422) {
    throw new CvdApiError(
      parseErrorDetail(data, "Submitted values failed validation. Please review the form inputs."),
      { status: 422 }
    );
  }

  if (response.status === 503) {
    throw new CvdApiError(
      String(url).includes("/cvd/")
        ? "The CVD prediction service is temporarily unavailable. Please try again shortly."
        : "The server is temporarily unavailable. Please try again shortly.",
      { status: 503, isUnavailable: true }
    );
  }

  throw new CvdApiError(
    parseErrorDetail(
      data,
      "An unexpected server error occurred. Please try again later."
    ),
    { status: response.status, isUnavailable: GATEWAY_COLD_STATUSES.has(response.status) }
  );
}

/**
 * Auth endpoints: wait for shared health availability before sending a single POST.
 * Never auto-retried after submission to prevent duplicate account creation or replay.
 */
export async function loginPatient({ email, password }) {
  return requestJson("/api/v1/auth/login", {
    method: "POST",
    body: {
      email: String(email || "").trim().toLowerCase(),
      password,
    },
    requireAuth: false,
    timeoutMessage: "Login request timed out. Please try again.",
  });
}

export async function registerPatient({ name, email, phone, password }) {
  return requestJson("/api/v1/auth/register", {
    method: "POST",
    body: {
      name: String(name || "").trim(),
      email: String(email || "").trim().toLowerCase(),
      phone,
      password,
    },
    requireAuth: false,
    timeoutMessage: "Registration request timed out. Please try again before retrying.",
  });
}

export async function requestPasswordReset({ email }) {
  return requestJson("/api/v1/auth/forgot-password", {
    method: "POST",
    body: { email: String(email || "").trim() },
    requireAuth: false,
  });
}

export async function confirmPasswordReset({ token, newPassword }) {
  return requestJson("/api/v1/auth/reset-password", {
    method: "POST",
    body: { token: String(token || "").trim(), new_password: newPassword },
    requireAuth: false,
  });
}

export async function getCurrentAuthPatient({ signal = null, clearOn401 = true } = {}) {
  return requestJson("/api/v1/auth/me", {
    method: "GET",
    requireAuth: true,
    signal,
    clearOn401,
    timeoutMs: 30000,
  });
}

export async function getPatientProfile({ signal = null, clearOn401 = true } = {}) {
  return requestJson("/api/v1/patients/me", {
    method: "GET",
    requireAuth: true,
    signal,
    clearOn401,
  });
}

export async function updatePatientProfile(payload) {
  return requestJson("/api/v1/patients/me", {
    method: "PATCH",
    body: payload,
    requireAuth: true,
    timeoutMessage: "Saving your profile timed out. Please try again.",
  });
}

export async function sendAiChatMessage({
  message,
  history = [],
  language = "English",
  requireAuth = false,
  timeoutMs = 30000,
}) {
  return requestJson("/api/v1/ai/chat", {
    method: "POST",
    body: { message, history, language },
    requireAuth,
    timeoutMs,
  });
}

/**
 * Stateless CVD prediction for guest users (does not persist to DB).
 */
export async function predictCvdGuest(payload) {
  return requestJson("/api/v1/cvd/predict", {
    method: "POST",
    body: payload,
    requireAuth: false,
    timeoutMessage:
      "The prediction request timed out while waiting for the server. Please try again.",
  });
}

/**
 * Authenticated CVD prediction and PostgreSQL persistence.
 * Never retries automatically on timeout to prevent duplicate saved records.
 */
export async function createCvdAssessment(payload) {
  return requestJson("/api/v1/cvd/assessments", {
    method: "POST",
    body: payload,
    requireAuth: true,
    timeoutMessage:
      "The submission timed out while waiting for the server. Your assessment may still have been saved—please check your Assessment History before attempting another submission.",
  });
}

/**
 * Paginated summary list of persisted CVD assessments for the authenticated patient.
 */
export async function getCvdHistory({ limit = 10, offset = 0, signal = null, clearOn401 = true } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return requestJson(`/api/v1/cvd/assessments?${params.toString()}`, {
    method: "GET",
    requireAuth: true,
    signal,
    clearOn401,
  });
}

/**
 * Full persisted detail for a single CVD assessment owned by the authenticated patient.
 */
export async function getCvdAssessmentDetail(assessmentId, { signal = null, clearOn401 = true } = {}) {
  const encodedId = encodeURIComponent(String(assessmentId));
  return requestJson(`/api/v1/cvd/assessments/${encodedId}`, {
    method: "GET",
    requireAuth: true,
    signal,
    clearOn401,
  });
}

/**
 * Read-only retrieval of legacy 13-feature Cleveland assessment history.
 */
export async function getLegacyClevelandHistory({ limit = 100, offset = 0, signal = null, clearOn401 = true } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return requestJson(`/api/v1/assessments?${params.toString()}`, {
    method: "GET",
    requireAuth: true,
    signal,
    clearOn401,
  });
}
