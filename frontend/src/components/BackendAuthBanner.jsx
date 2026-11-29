import { RefreshCw } from "lucide-react";
import { BACKEND_MESSAGES } from "../api/backendHealth";
import { useBackendHealth } from "../context/useBackendHealth";
import { Alert, Button } from "./ui";

/**
 * Shared inline connection status feedback for authentication forms.
 * Keeps entered credentials intact and avoids duplicating retry logic across pages.
 */
function BackendAuthBanner({ isSubmitting = false, onRetry = null }) {
  const { isChecking, isConnecting, isUnavailable, retryConnection } = useBackendHealth();

  if (isUnavailable) {
    return (
      <Alert
        variant="error"
        title={BACKEND_MESSAGES.unavailableTitle}
        actions={
          <Button
            type="button"
            variant="primary"
            size="sm"
            leftIcon={<RefreshCw size={14} aria-hidden="true" />}
            onClick={() => {
              if (onRetry) onRetry();
              retryConnection();
            }}
          >
            Retry Connection
          </Button>
        }
      >
        {BACKEND_MESSAGES.unavailableDescription}
      </Alert>
    );
  }

  if (isConnecting || (isSubmitting && isChecking)) {
    return (
      <Alert variant="info" title={BACKEND_MESSAGES.connectingTitle}>
        {BACKEND_MESSAGES.connectingDescription}
      </Alert>
    );
  }

  return null;
}

export default BackendAuthBanner;
