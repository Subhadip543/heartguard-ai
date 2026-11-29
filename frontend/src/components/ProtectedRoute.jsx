import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/useAuth";

/**
 * Guard for authenticated patient/clinician routes.
 * Preserves attempted location in router state for seamless post-login return.
 */
export function ProtectedRoute({ children }) {
  const location = useLocation();
  const { isAuthenticated } = useAuth();

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: `${location.pathname}${location.search}${location.hash}`,
        }}
      />
    );
  }

  return children;
}

/**
 * Guard for /login and /register so browser Back/Forward while authenticated
 * stays cleanly inside the workspace instead of dumping users back onto Sign In.
 */
export function PublicOnlyAuthRoute({ children }) {
  const location = useLocation();
  const { isAuthenticated } = useAuth();

  if (isAuthenticated) {
    const rawFrom =
      typeof location.state?.from === "string" ? location.state.from : "/dashboard";
    const safeTarget =
      rawFrom.startsWith("/") &&
      !rawFrom.startsWith("//") &&
      !rawFrom.startsWith("/login") &&
      !rawFrom.startsWith("/register")
        ? rawFrom
        : "/dashboard";
    return <Navigate to={safeTarget} replace />;
  }

  return children;
}
