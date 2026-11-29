import { useSyncExternalStore } from "react";
import {
  BackendStatus,
  ensureBackendAvailable,
  getBackendHealthSnapshot,
  retryConnection,
  startBackendWakeup,
  subscribeBackendHealth,
} from "../api/backendHealth";

export function useBackendHealth() {
  const state = useSyncExternalStore(
    subscribeBackendHealth,
    getBackendHealthSnapshot,
    getBackendHealthSnapshot
  );

  return {
    ...state,
    isChecking: state.status === BackendStatus.CHECKING,
    isConnecting: state.status === BackendStatus.CONNECTING,
    isConnected: state.status === BackendStatus.CONNECTED,
    isUnavailable: state.status === BackendStatus.UNAVAILABLE,
    startBackendWakeup,
    ensureBackendAvailable,
    retryConnection,
  };
}
