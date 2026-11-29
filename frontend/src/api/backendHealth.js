/**
 * Centralized backend availability and Render cold-start wake-up manager.
 *
 * Architecture:
 * - Single module-level state machine shared across the entire frontend.
 * - Uses GET /api/v1/health via same-origin relative path (or VITE_API_BASE_URL if set).
 * - Deduplicates simultaneous wake-up requests through one inflight promise.
 * - Stops polling immediately once connected and pauses retry timers while tab is hidden.
 * - Retries transient cold-start failures (network errors, timeouts, 408, 429, 5xx)
 *   using capped exponential backoff + jitter up to ~90 seconds.
 * - Never retries permanent 4xx client errors as cold-start failures.
 */

export const BACKEND_HEALTH_PATH = "/api/v1/health";
export const RENDER_BACKEND_ORIGIN = "https://heartguard-ai-backend.onrender.com";

export const BackendStatus = Object.freeze({
  CHECKING: "checking",
  CONNECTING: "connecting",
  CONNECTED: "connected",
  UNAVAILABLE: "unavailable",
});

export const BACKEND_MESSAGES = Object.freeze({
  connectingTitle: "Connecting to HeartGuard AI",
  connectingDescription: "Our server is starting up. This may take a moment.",
  unavailableTitle: "Unable to Connect to HeartGuard AI",
  unavailableDescription:
    "Our server is taking longer than expected to respond. Please try connecting again.",
});

const MAX_WAKE_DURATION_MS = 90_000;
const SLOW_NOTICE_DELAY_MS = 1_200;
const BASE_RETRY_DELAY_MS = 2_000;
const MAX_RETRY_DELAY_MS = 10_000;
const MIN_PROBE_TIMEOUT_MS = 4_000;
const MAX_PROBE_TIMEOUT_MS = 28_000;

export function resolveApiUrl(path) {
  if (!path || typeof path !== "string") return path;
  if (/^https?:\/\//i.test(path)) return path;

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const configuredBase = import.meta.env?.VITE_API_BASE_URL;
  if (typeof configuredBase === "string" && configuredBase.trim()) {
    return `${configuredBase.trim().replace(/\/+$/, "")}${normalizedPath}`;
  }
  return normalizedPath;
}

const listeners = new Set();

let snapshot = Object.freeze({
  status: BackendStatus.CHECKING,
  attempts: 0,
  lastError: "",
  lastStatusCode: null,
  startedAt: null,
  connectedAt: null,
  hasExperiencedColdStart: false,
});

let activeGeneration = 0;
let inflightWakePromise = null;
let activeProbeController = null;
let slowNoticeTimer = null;
let visibilityInitialized = false;
let resumeVisibilityWaiter = null;

function emitSnapshot(partial) {
  const next = Object.freeze({
    ...snapshot,
    ...partial,
  });

  const unchanged =
    next.status === snapshot.status &&
    next.attempts === snapshot.attempts &&
    next.lastError === snapshot.lastError &&
    next.lastStatusCode === snapshot.lastStatusCode &&
    next.startedAt === snapshot.startedAt &&
    next.connectedAt === snapshot.connectedAt &&
    next.hasExperiencedColdStart === snapshot.hasExperiencedColdStart;

  if (unchanged) return;
  snapshot = next;
  listeners.forEach((listener) => {
    try {
      listener();
    } catch {
      // Ignore individual subscriber errors
    }
  });
}

function clearSlowNoticeTimer() {
  if (slowNoticeTimer !== null) {
    clearTimeout(slowNoticeTimer);
    slowNoticeTimer = null;
  }
}

function isPageHidden() {
  return typeof document !== "undefined" && document.visibilityState === "hidden";
}

function ensureVisibilityListener() {
  if (visibilityInitialized || typeof document === "undefined") return;
  visibilityInitialized = true;

  document.addEventListener("visibilitychange", () => {
    if (!isPageHidden() && resumeVisibilityWaiter) {
      const wake = resumeVisibilityWaiter;
      resumeVisibilityWaiter = null;
      wake();
    }
  });
}

function isTransientHttpStatus(status) {
  if (!status) return true;
  if (status === 408 || status === 429) return true;
  return status >= 500 && status <= 599;
}

function waitForDelayOrVisibility(delayMs, generation) {
  return new Promise((resolve) => {
    if (generation !== activeGeneration) {
      resolve(false);
      return;
    }

    let settled = false;
    let timerId = null;

    const finish = (shouldContinue) => {
      if (settled) return;
      settled = true;
      if (timerId !== null) {
        clearTimeout(timerId);
        timerId = null;
      }
      if (resumeVisibilityWaiter === onVisibilityWake) {
        resumeVisibilityWaiter = null;
      }
      resolve(shouldContinue && generation === activeGeneration);
    };

    const onVisibilityWake = () => {
      // Wait 50ms briefly so generation/timeout settle before firing resumed probe
      timerId = setTimeout(() => finish(true), 50);
    };

    if (isPageHidden()) {
      resumeVisibilityWaiter = onVisibilityWake;
      return;
    }

    resumeVisibilityWaiter = () => {
      if (settled) return;
      if (timerId !== null) clearTimeout(timerId);
      finish(true);
    };

    timerId = setTimeout(() => {
      if (isPageHidden()) {
        // Hold off background retry timer while tab stays hidden
        resumeVisibilityWaiter = onVisibilityWake;
        return;
      }
      finish(true);
    }, delayMs);
  });
}

function computeBackoffWithJitter(attemptIndex, remainingMs) {
  const exponential = Math.min(
    MAX_RETRY_DELAY_MS,
    Math.round(BASE_RETRY_DELAY_MS * Math.pow(1.6, Math.max(0, attemptIndex - 1)))
  );
  const jitterMultiplier = 0.85 + Math.random() * 0.3;
  const candidate = Math.round(exponential * jitterMultiplier);
  return Math.max(250, Math.min(candidate, Math.max(250, remainingMs - 400)));
}

async function runSingleHealthProbe(timeoutMs, generation) {
  if (generation !== activeGeneration) {
    return { kind: "cancelled" };
  }

  const controller = new AbortController();
  activeProbeController = controller;
  let timedOut = false;

  const abortTimer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(resolveApiUrl(BACKEND_HEALTH_PATH), {
      method: "GET",
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    if (generation !== activeGeneration) {
      return { kind: "cancelled" };
    }

    if (response.ok) {
      const payload = await response.json().catch(() => null);
      if (payload && payload.status === "unhealthy") {
        return { kind: "transient", statusCode: response.status, error: "Backend reported unhealthy." };
      }
      return { kind: "healthy", statusCode: response.status };
    }

    if (isTransientHttpStatus(response.status)) {
      return {
        kind: "transient",
        statusCode: response.status,
        error: `Gateway or server waking (${response.status}).`,
      };
    }

    return {
      kind: "permanent",
      statusCode: response.status,
      error: `Health check returned HTTP ${response.status}.`,
    };
  } catch (err) {
    if (generation !== activeGeneration) {
      return { kind: "cancelled" };
    }
    return {
      kind: "transient",
      statusCode: 0,
      error: timedOut
        ? "Health request timed out while server starts up."
        : err?.message || "Network error while contacting backend.",
    };
  } finally {
    clearTimeout(abortTimer);
    if (activeProbeController === controller) {
      activeProbeController = null;
    }
  }
}

async function executeWakeupLoop(generation) {
  ensureVisibilityListener();
  const startedAt = Date.now();
  const deadline = startedAt + MAX_WAKE_DURATION_MS;

  clearSlowNoticeTimer();
  slowNoticeTimer = setTimeout(() => {
    if (generation === activeGeneration && snapshot.status === BackendStatus.CHECKING) {
      emitSnapshot({
        status: BackendStatus.CONNECTING,
        hasExperiencedColdStart: true,
      });
    }
  }, SLOW_NOTICE_DELAY_MS);

  let attempt = 0;

  while (generation === activeGeneration) {
    const remainingMs = deadline - Date.now();
    if (remainingMs <= 0) {
      clearSlowNoticeTimer();
      emitSnapshot({
        status: BackendStatus.UNAVAILABLE,
        lastError: "Connection attempt timed out after 90 seconds.",
      });
      return { ok: false, status: BackendStatus.UNAVAILABLE };
    }

    attempt += 1;
    const probeTimeoutMs = Math.min(
      MAX_PROBE_TIMEOUT_MS,
      Math.max(MIN_PROBE_TIMEOUT_MS, remainingMs)
    );

    const probeResult = await runSingleHealthProbe(probeTimeoutMs, generation);

    if (generation !== activeGeneration || probeResult.kind === "cancelled") {
      return { ok: false, status: snapshot.status, cancelled: true };
    }

    if (probeResult.kind === "healthy") {
      clearSlowNoticeTimer();
      emitSnapshot({
        status: BackendStatus.CONNECTED,
        attempts: attempt,
        lastError: "",
        lastStatusCode: probeResult.statusCode,
        connectedAt: Date.now(),
      });
      return { ok: true, status: BackendStatus.CONNECTED };
    }

    if (probeResult.kind === "permanent") {
      clearSlowNoticeTimer();
      emitSnapshot({
        status: BackendStatus.UNAVAILABLE,
        attempts: attempt,
        lastError: probeResult.error,
        lastStatusCode: probeResult.statusCode,
      });
      return {
        ok: false,
        status: BackendStatus.UNAVAILABLE,
        statusCode: probeResult.statusCode,
        permanent: true,
      };
    }

    // Transient failure: promote immediately from "checking" -> "connecting"
    clearSlowNoticeTimer();
    emitSnapshot({
      status: BackendStatus.CONNECTING,
      attempts: attempt,
      lastError: probeResult.error,
      lastStatusCode: probeResult.statusCode,
      hasExperiencedColdStart: true,
    });

    const postProbeRemaining = deadline - Date.now();
    if (postProbeRemaining <= 700) {
      emitSnapshot({
        status: BackendStatus.UNAVAILABLE,
        attempts: attempt,
        lastError: probeResult.error || "Unable to connect within timeout window.",
        lastStatusCode: probeResult.statusCode,
      });
      return { ok: false, status: BackendStatus.UNAVAILABLE };
    }

    const waitMs = computeBackoffWithJitter(attempt, postProbeRemaining);
    const shouldContinue = await waitForDelayOrVisibility(waitMs, generation);
    if (!shouldContinue) {
      return { ok: false, status: snapshot.status, cancelled: true };
    }
  }

  return { ok: false, status: snapshot.status, cancelled: true };
}

/**
 * Starts or joins the single shared backend health wake-up process.
 */
export function startBackendWakeup({ force = false } = {}) {
  if (!force) {
    if (snapshot.status === BackendStatus.CONNECTED) {
      return Promise.resolve({ ok: true, status: BackendStatus.CONNECTED });
    }
    if (inflightWakePromise) {
      return inflightWakePromise;
    }
  } else if (inflightWakePromise && snapshot.status === BackendStatus.CONNECTING) {
    // Avoid spawning duplicate overlapping loops when already actively connecting
    return inflightWakePromise;
  }

  activeGeneration += 1;
  const generation = activeGeneration;

  clearSlowNoticeTimer();
  if (activeProbeController) {
    activeProbeController.abort();
    activeProbeController = null;
  }
  if (resumeVisibilityWaiter) {
    resumeVisibilityWaiter = null;
  }

  const preserveColdStartFlag = snapshot.hasExperiencedColdStart;
  emitSnapshot({
    status: force ? BackendStatus.CONNECTING : BackendStatus.CHECKING,
    attempts: 0,
    lastError: "",
    lastStatusCode: null,
    startedAt: Date.now(),
    hasExperiencedColdStart: force || preserveColdStartFlag,
  });

  const promise = executeWakeupLoop(generation).finally(() => {
    if (generation === activeGeneration) {
      inflightWakePromise = null;
    }
  });

  inflightWakePromise = promise;
  return promise;
}

/**
 * Ensures the backend is awake before interactive submissions or cold reads.
 * Shares any active wake-up sequence instead of launching duplicate health calls.
 */
export function ensureBackendAvailable({ allowRetryFromUnavailable = true } = {}) {
  if (snapshot.status === BackendStatus.CONNECTED) {
    return Promise.resolve({ ok: true, status: BackendStatus.CONNECTED });
  }
  if (inflightWakePromise) {
    return inflightWakePromise;
  }
  if (snapshot.status === BackendStatus.UNAVAILABLE) {
    if (!allowRetryFromUnavailable) {
      return Promise.resolve({ ok: false, status: BackendStatus.UNAVAILABLE });
    }
    return startBackendWakeup({ force: true });
  }
  return startBackendWakeup({ force: false });
}

/**
 * Explicit user-triggered Retry Connection handler.
 */
export function retryConnection() {
  if (inflightWakePromise) {
    return inflightWakePromise;
  }
  return startBackendWakeup({ force: true });
}

/**
 * Marks the backend as connected when a real API response (2xx/4xx) succeeds.
 */
export function markBackendConnected(statusCode = 200) {
  clearSlowNoticeTimer();
  emitSnapshot({
    status: BackendStatus.CONNECTED,
    lastError: "",
    lastStatusCode: statusCode,
    connectedAt: Date.now(),
  });
}

/**
 * Signals that an idempotent GET hit a cold-start gateway failure (e.g., idle spin-down),
 * allowing centralized recovery without extra duplicate polling loops.
 */
export function markBackendSuspectedCold() {
  if (inflightWakePromise) {
    return inflightWakePromise;
  }
  return startBackendWakeup({ force: true });
}

export function getBackendHealthSnapshot() {
  return snapshot;
}

export function subscribeBackendHealth(listener) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
