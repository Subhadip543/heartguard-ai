import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { WifiOff, RefreshCw } from "lucide-react";
import {
  BACKEND_MESSAGES,
  BackendStatus,
  retryConnection,
  startBackendWakeup,
} from "../api/backendHealth";
import { useBackendHealth } from "../context/useBackendHealth";
import "./BackendConnectionNotice.css";

const INLINE_BANNER_ROUTES = new Set([
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
]);

function BackendConnectionNotice() {
  const { pathname } = useLocation();
  const { status } = useBackendHealth();

  useEffect(() => {
    startBackendWakeup();
  }, []);

  const normalizedPath = pathname === "/" ? "/" : pathname.replace(/\/+$/, "");
  const hasInlineAuthBanner = INLINE_BANNER_ROUTES.has(normalizedPath);
  const isConnecting = status === BackendStatus.CONNECTING;
  const isUnavailable = status === BackendStatus.UNAVAILABLE;

  if (hasInlineAuthBanner || (!isConnecting && !isUnavailable)) {
    return null;
  }

  return (
    <div
      className="hg-backend-notice-region"
      aria-live="polite"
      aria-atomic="true"
    >
      <div
        className={`hg-backend-notice ${isUnavailable ? "is-unavailable" : "is-connecting"}`}
        role={isUnavailable ? "alert" : "status"}
        data-backend-status={status}
      >
        <div className="hg-backend-notice__icon" aria-hidden="true">
          {isUnavailable ? (
            <WifiOff size={18} strokeWidth={2.1} />
          ) : (
            <span className="hg-backend-notice__spinner" />
          )}
        </div>

        <div className="hg-backend-notice__copy">
          <strong className="hg-backend-notice__title">
            {isUnavailable
              ? BACKEND_MESSAGES.unavailableTitle
              : BACKEND_MESSAGES.connectingTitle}
          </strong>
          <p className="hg-backend-notice__desc">
            {isUnavailable
              ? BACKEND_MESSAGES.unavailableDescription
              : BACKEND_MESSAGES.connectingDescription}
          </p>
        </div>

        {isUnavailable && (
          <div className="hg-backend-notice__actions">
            <button
              type="button"
              className="hg-btn hg-btn--primary hg-btn--sm hg-backend-notice__retry"
              onClick={() => retryConnection()}
            >
              <RefreshCw size={14} aria-hidden="true" />
              Retry Connection
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default BackendConnectionNotice;
