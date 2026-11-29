import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { Eye, EyeOff, User, Mail, Phone, Lock } from "lucide-react";
import { Alert, Button, Input } from "../components/ui";
import BackendAuthBanner from "../components/BackendAuthBanner";
import { CvdApiError, registerPatient } from "../api/cvdClient";
import { useBackendHealth } from "../context/useBackendHealth";
import AuthLayout from "./AuthLayout";

function Registration() {
  const navigate = useNavigate();
  const { isChecking, isConnecting, isUnavailable } = useBackendHealth();

  const [formData, setFormData] = useState({
    name: "",
    email: "",
    phone: "",
    password: "",
    confirmPassword: "",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value,
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError("");
    setMessage("");

    const { name, email, phone, password, confirmPassword } = formData;

    if (!/^[A-Za-z ]+$/.test(name.trim())) {
      setError("Please enter a valid name.");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Please enter a valid email address.");
      return;
    }

    if (!/^[0-9]{10}$/.test(phone)) {
      setError("Phone number must contain exactly 10 digits.");
      return;
    }

    if (!/^(?=.*[a-z])(?=.*[A-Z])(?=.*[^A-Za-z0-9]).{8,}$/.test(password)) {
      setError(
        "Password must contain at least 8 characters, one uppercase, one lowercase and one special character."
      );
      return;
    }

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    try {
      setLoading(true);

      await registerPatient({
        name,
        email,
        phone,
        password,
      });

      setMessage("Registration successful! Redirecting to login...");

      setTimeout(() => {
        navigate("/login", { replace: true });
      }, 1500);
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
      panelTitle="Create your"
      panelAccent="preventive health account."
      panelDescription="Persist cardiovascular assessments, maintain baseline vitals in your profile, and export verified PDF clinical summaries."
    >
      <div className="hg-auth-header">
        <h2>Create Your Account</h2>
        <p>Join HeartGuard AI to save and track your heart health assessments.</p>
      </div>

      <form className="hg-auth-form" onSubmit={handleSubmit}>
        <Input
          id="reg-name"
          label="Full Name"
          type="text"
          name="name"
          placeholder="Enter your full name"
          value={formData.name}
          onChange={handleChange}
          prefixIcon={<User size={16} />}
          autoComplete="name"
          required
        />

        <Input
          id="reg-email"
          label="Email Address"
          type="email"
          name="email"
          placeholder="Enter your email"
          value={formData.email}
          onChange={handleChange}
          prefixIcon={<Mail size={16} />}
          autoComplete="email"
          required
        />

        <Input
          id="reg-phone"
          label="Phone Number"
          type="tel"
          name="phone"
          placeholder="Enter 10-digit phone number"
          value={formData.phone}
          onChange={handleChange}
          prefixIcon={<Phone size={16} />}
          maxLength={10}
          tabular
          required
        />

        <div className="hg-auth-password-wrap">
          <Input
            id="reg-password"
            label="Password"
            type={showPassword ? "text" : "password"}
            name="password"
            placeholder="8+ chars, upper, lower & special"
            value={formData.password}
            onChange={handleChange}
            prefixIcon={<Lock size={16} />}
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
          id="reg-confirm-password"
          label="Confirm Password"
          type={showPassword ? "text" : "password"}
          name="confirmPassword"
          placeholder="Confirm your password"
          value={formData.confirmPassword}
          onChange={handleChange}
          prefixIcon={<Lock size={16} />}
          autoComplete="new-password"
          required
        />

        <BackendAuthBanner isSubmitting={loading} onRetry={() => setError("")} />

        {error && !isUnavailable && !(loading && (isChecking || isConnecting)) && (
          <Alert variant="error" title="Registration error">
            {error}
          </Alert>
        )}

        {message && (
          <Alert variant="success" title="Account created">
            {message}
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
              : "Registering..."
            : "Create Account"}
        </Button>
      </form>

      <div className="hg-auth-footer-links">
        Already have an account? <Link to="/login">Login</Link>
      </div>
    </AuthLayout>
  );
}

export default Registration;
