import { useState } from "react";
import { Link } from "react-router-dom";
import { Mail, ShieldCheck, ArrowRight } from "lucide-react";
import { Alert, Button, Input } from "../components/ui";
import BackendAuthBanner from "../components/BackendAuthBanner";
import { requestPasswordReset } from "../api/cvdClient";
import AuthLayout from "./AuthLayout";

function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [debugToken, setDebugToken] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();

    const trimmedEmail = email.trim();

    if (!trimmedEmail) {
      setError("Please enter your email address.");
      return;
    }

    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailPattern.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const data = await requestPasswordReset({ email: trimmedEmail });

      setSubmitted(true);
      if (data?.debug_token) {
        setDebugToken(data.debug_token);
      }
    } catch (err) {
      setError(
        err?.message || "Failed to connect to the server. Please check your backend and try again."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleResend = () => {
    setSubmitted(false);
    setError("");
    setDebugToken("");
  };

  return (
    <AuthLayout
      panelTitle="Recover access to"
      panelAccent="your patient records."
      panelDescription="Reset tokens are single-use and time-limited to keep your cardiovascular assessments protected."
      backTo="/login"
      backLabel="Back to Login"
    >
      {!submitted ? (
        <>
          <div className="hg-auth-header">
            <h2>Forgot Password?</h2>
            <p>
              Enter the email address associated with your HeartGuard AI account
              to receive a password reset link.
            </p>
          </div>

          <form className="hg-auth-form" onSubmit={handleSubmit} noValidate>
            <Input
              id="forgot-email"
              label="Email Address"
              type="email"
              placeholder="Enter your registered email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                setError("");
              }}
              prefixIcon={<Mail size={16} />}
              autoComplete="email"
              disabled={loading}
              error={error}
              required
            />

            <BackendAuthBanner isSubmitting={loading} onRetry={() => setError("")} />

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={loading}
              rightIcon={<ArrowRight size={16} aria-hidden="true" />}
            >
              {loading ? "Generating Link..." : "Send Reset Link"}
            </Button>
          </form>
        </>
      ) : (
        <div>
          <div className="hg-auth-header">
            <h2>Check Your Email</h2>
            <p>
              If an account exists with the following email, password reset
              instructions have been generated:
            </p>
          </div>

          <div className="hg-auth-email-chip">
            <Mail size={16} aria-hidden="true" />
            <strong>{email}</strong>
          </div>

          <Alert variant="info">
            Reset links are single-use and expire in 15 minutes.
          </Alert>

          {debugToken && (
            <div className="hg-auth-debug-box">
              <div className="hg-auth-debug-box__title">
                <ShieldCheck size={15} aria-hidden="true" />
                <span>Development Mode Link</span>
              </div>
              <p>
                SMTP is unconfigured in local development. Use the generated reset
                link below:
              </p>
              <Button
                as={Link}
                to={`/reset-password?token=${encodeURIComponent(debugToken)}`}
                variant="primary"
                size="md"
                fullWidth
                rightIcon={<ArrowRight size={15} aria-hidden="true" />}
              >
                Reset Password Now
              </Button>
            </div>
          )}

          <div style={{ marginTop: "16px" }}>
            <Button
              type="button"
              variant="outline"
              size="md"
              fullWidth
              onClick={handleResend}
            >
              Try Another Email
            </Button>
          </div>

          <div className="hg-auth-footer-links">
            <Link to="/login">Return to Login</Link>
          </div>
        </div>
      )}
    </AuthLayout>
  );
}

export default ForgotPassword;
