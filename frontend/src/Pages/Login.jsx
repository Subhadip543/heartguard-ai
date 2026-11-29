import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, Mail, Lock } from "lucide-react";
import { Alert, Button, Input } from "../components/ui";
import BackendAuthBanner from "../components/BackendAuthBanner";
import { CvdApiError, loginPatient } from "../api/cvdClient";
import { setAuthSession } from "../api/authSession";
import { useBackendHealth } from "../context/useBackendHealth";
import AuthLayout from "./AuthLayout";

function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { isChecking, isConnecting, isUnavailable } = useBackendHealth();

  const [showPassword, setShowPassword] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleLogin = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError("");
    setLoading(true);

    try {
      const data = await loginPatient({ email, password });

      if (!data?.token || !data?.patient) {
        throw new Error("Invalid login response from server.");
      }

      setAuthSession(data.token, data.patient);

      const fromTarget =
        typeof location.state?.from === "string" &&
        location.state.from.startsWith("/") &&
        !location.state.from.startsWith("//") &&
        !location.state.from.startsWith("/login") &&
        !location.state.from.startsWith("/register")
          ? location.state.from
          : "/dashboard";

      navigate(fromTarget, { replace: true });
    } catch (err) {
      if (err instanceof CvdApiError && err.isUnavailable) {
        setError(err.message);
      } else {
        setError(err?.message || "Something went wrong. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      panelTitle="Access your"
      panelAccent="cardiovascular workspace."
      panelDescription="Sign in to view saved cardiovascular screenings, longitudinal risk trends, clinical profile settings, and medical PDF reports."
    >
      <div className="hg-auth-header">
        <h2>Welcome Back</h2>
        <p>Sign in to access your HeartGuard AI account.</p>
      </div>

      <form className="hg-auth-form" onSubmit={handleLogin}>
        <Input
          id="email"
          label="Email Address"
          type="email"
          placeholder="Enter your email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          prefixIcon={<Mail size={16} />}
          autoComplete="email"
          required
        />

        <div className="hg-auth-password-wrap">
          <Input
            id="password"
            label="Password"
            type={showPassword ? "text" : "password"}
            placeholder="Enter your password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            prefixIcon={<Lock size={16} />}
            autoComplete="current-password"
            required
          />
          <button
            type="button"
            className="hg-auth-toggle-pw"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? "Hide password" : "Show password"}
          >
            {showPassword ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
          </button>
        </div>

        <div className="hg-auth-row-between">
          <Link to="/forgot-password" className="hg-auth-link">
            Forgot Password?
          </Link>
        </div>

        <BackendAuthBanner isSubmitting={loading} onRetry={() => setError("")} />

        {error && !isUnavailable && !(loading && (isChecking || isConnecting)) && (
          <Alert variant="error" title="Sign in failed">
            {error}
          </Alert>
        )}

        <Button
          type="submit"
          variant="primary"
          size="lg"
          fullWidth
          loading={loading}
        >
          {loading
            ? isChecking || isConnecting
              ? "Connecting to server..."
              : "Logging in..."
            : "Login"}
        </Button>
      </form>

      <div className="hg-auth-footer-links">
        Don&apos;t have an account? <Link to="/register">Register Now</Link>
      </div>
    </AuthLayout>
  );
}

export default Login;
