import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { LockKeyhole, Eye, EyeOff, ArrowRight } from "lucide-react";
import { Alert, Button, Input } from "../components/ui";
import BackendAuthBanner from "../components/BackendAuthBanner";
import { confirmPasswordReset } from "../api/cvdClient";
import { useBackendHealth } from "../context/useBackendHealth";
import AuthLayout from "./AuthLayout";

function ResetPassword() {
  const { isChecking, isConnecting, isUnavailable } = useBackendHealth();
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!token.trim()) {
      setError("Reset token is missing from the URL. Please request a new reset link.");
      return;
    }

    if (newPassword.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match. Please verify and try again.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      await confirmPasswordReset({
        token: token.trim(),
        newPassword,
      });

      setSuccess(true);
    } catch (err) {
      setError(err?.message || "Failed to reset password. Please check your backend.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      panelTitle="Set your new"
      panelAccent="secure password."
      panelDescription="Choose a strong password with at least 8 characters to protect your HeartGuard AI records."
      highlights={[
        "Argon2 cryptographic password hashing",
        "Single-use reset token verification",
      ]}
      backTo="/login"
      backLabel="Back to Login"
    >
      {!success ? (
        <>
          <div className="hg-auth-header">
            <h2>Reset Password</h2>
            <p>Enter your new password below to update your account.</p>
          </div>

          {!token.trim() && (
            <div style={{ marginBottom: "16px" }}>
              <Alert variant="error">
                No reset token detected in the URL. Please use the link sent to your email.
              </Alert>
            </div>
          )}

          <form className="hg-auth-form" onSubmit={handleSubmit} noValidate>
            <div className="hg-auth-password-wrap">
              <Input
                id="new-password"
                label="New Password"
                type={showPassword ? "text" : "password"}
                placeholder="At least 8 characters"
                value={newPassword}
                onChange={(event) => {
                  setNewPassword(event.target.value);
                  setError("");
                }}
                prefixIcon={<LockKeyhole size={16} />}
                disabled={loading || !token.trim()}
                autoComplete="new-password"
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

            <Input
              id="confirm-password"
              label="Confirm New Password"
              type={showPassword ? "text" : "password"}
              placeholder="Repeat your new password"
              value={confirmPassword}
              onChange={(event) => {
                setConfirmPassword(event.target.value);
                setError("");
              }}
              prefixIcon={<LockKeyhole size={16} />}
              disabled={loading || !token.trim()}
              autoComplete="new-password"
              required
            />

            <BackendAuthBanner isSubmitting={loading} onRetry={() => setError("")} />

            {error && !isUnavailable && !(loading && (isChecking || isConnecting)) && (
              <Alert variant="error">
                {error}
              </Alert>
            )}

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={loading}
              disabled={loading || !token.trim()}
              rightIcon={<ArrowRight size={16} aria-hidden="true" />}
            >
              {loading ? "Updating Password..." : "Update Password"}
            </Button>
          </form>

          {!token.trim() && (
            <div className="hg-auth-footer-links">
              <Link to="/forgot-password">Request a new password reset link</Link>
            </div>
          )}
        </>
      ) : (
        <div>
          <div className="hg-auth-header">
            <h2>Password Reset</h2>
            <p>
              Your account password has been updated securely. You can now log in
              with your new credentials.
            </p>
          </div>

          <Alert variant="success">
            Password updated successfully.
          </Alert>

          <div style={{ marginTop: "20px" }}>
            <Button
              as={Link}
              to="/login"
              variant="primary"
              size="lg"
              fullWidth
              rightIcon={<ArrowRight size={16} aria-hidden="true" />}
            >
              Proceed to Login
            </Button>
          </div>
        </div>
      )}
    </AuthLayout>
  );
}

export default ResetPassword;
