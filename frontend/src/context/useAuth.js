import { useSyncExternalStore } from "react";
import {
  clearAuthSession,
  getAuthSnapshot,
  setAuthSession,
  subscribeAuthSession,
  updateStoredPatient,
} from "../api/authSession";

export function useAuth() {
  const session = useSyncExternalStore(
    subscribeAuthSession,
    getAuthSnapshot,
    getAuthSnapshot
  );

  return {
    token: session.token,
    patient: session.patient,
    isAuthenticated: session.isAuthenticated,
    setAuthSession,
    updateStoredPatient,
    clearAuthSession,
  };
}
