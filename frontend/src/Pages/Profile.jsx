import { useEffect, useState, useMemo } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  User,
  HeartPulse,
  Activity,
  ShieldCheck,
  MapPin,
  PhoneCall,
  SlidersHorizontal,
  LogOut,
  Save,
  Lock,
} from "lucide-react";
import DashboardSidebar from "../DashboardSidebar";
import { Alert, Button, Skeleton, SkeletonGroup } from "../components/ui";
import {
  CvdApiError,
  clearAuthSession,
  getAuthToken,
  getPatientProfile,
  updatePatientProfile,
} from "../api/cvdClient";
import { updateStoredPatient } from "../api/authSession";
import "./Profile.css";

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

function Profile() {
  const navigate = useNavigate();
  const location = useLocation();

  const [profile, setProfile] = useState(() => {
    try {
      const cached = sessionStorage.getItem("heartcarePatient");
      return cached ? JSON.parse(cached) : null;
    } catch {
      return null;
    }
  });

  // Core editable fields
  const [name, setName] = useState(() => profile?.name || "");
  const [phone, setPhone] = useState(() => profile?.phone || "");

  // Optional medical fields
  const [bloodGroup, setBloodGroup] = useState(() => profile?.blood_group || "");
  const [height, setHeight] = useState(() =>
    profile?.height !== null && profile?.height !== undefined ? String(profile.height) : ""
  );
  const [weight, setWeight] = useState(() =>
    profile?.weight !== null && profile?.weight !== undefined ? String(profile.weight) : ""
  );
  const [medicalConditions, setMedicalConditions] = useState(
    () => profile?.medical_conditions || ""
  );
  const [allergies, setAllergies] = useState(() => profile?.allergies || "");
  const [medications, setMedications] = useState(() => profile?.medications || "");

  // Optional emergency & location fields
  const [emergencyContact, setEmergencyContact] = useState(
    () => profile?.emergency_contact || ""
  );
  const [city, setCity] = useState(() => profile?.city || "");
  const [address, setAddress] = useState(() => profile?.address || "");

  const [loading, setLoading] = useState(!profile);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const updateStateFromData = (data) => {
    if (!data) return;
    setName(data.name || "");
    setPhone(data.phone || "");
    setBloodGroup(data.blood_group || "");
    setHeight(data.height !== null && data.height !== undefined ? String(data.height) : "");
    setWeight(data.weight !== null && data.weight !== undefined ? String(data.weight) : "");
    setMedicalConditions(data.medical_conditions || "");
    setAllergies(data.allergies || "");
    setMedications(data.medications || "");
    setEmergencyContact(data.emergency_contact || "");
    setCity(data.city || "");
    setAddress(data.address || "");
  };

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    const fetchProfile = async () => {
      const token = getAuthToken();

      if (!token) {
        navigate("/login", { replace: true });
        return;
      }

      try {
        const data = await getPatientProfile({ signal: controller.signal });
        if (cancelled) return;

        setProfile(data);
        updateStateFromData(data);
        updateStoredPatient(data);
      } catch (err) {
        if (cancelled || err?.name === "AbortError") return;
        if (err instanceof CvdApiError && err.isAuthError) {
          clearAuthSession({ expectedToken: token });
          navigate("/login", { replace: true });
          return;
        }
        setError(err?.message || "Something went wrong.");
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    fetchProfile();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [navigate]);

  useEffect(() => {
    if (!loading && location.hash === "#emergency-contact") {
      const targetEl = document.getElementById("profile-emergency");
      const sectionEl = document.getElementById("emergency-contact");
      (targetEl || sectionEl)?.scrollIntoView({ behavior: "smooth", block: "center" });
      if (targetEl) {
        setTimeout(() => targetEl.focus(), 250);
      }
    }
  }, [loading, location.hash]);

  // Live BMI calculation
  const bmiInfo = useMemo(() => {
    const numHeight = parseFloat(height);
    const numWeight = parseFloat(weight);

    if (
      !isNaN(numHeight) &&
      numHeight >= 50 &&
      numHeight <= 280 &&
      !isNaN(numWeight) &&
      numWeight >= 15 &&
      numWeight <= 400
    ) {
      const heightInMeters = numHeight / 100;
      const score = numWeight / (heightInMeters * heightInMeters);
      const bmiValue = score.toFixed(1);

      if (score < 18.5) {
        return { value: bmiValue, category: "Underweight", tone: "blue" };
      } else if (score < 25) {
        return { value: bmiValue, category: "Normal Weight", tone: "green" };
      } else if (score < 30) {
        return { value: bmiValue, category: "Overweight", tone: "amber" };
      } else {
        return { value: bmiValue, category: "Obese", tone: "red" };
      }
    }

    return null;
  }, [height, weight]);

  const handleUpdate = async (event) => {
    event.preventDefault();

    setError("");
    setSuccess("");

    const trimmedName = name.trim();
    const trimmedPhone = phone.trim();

    if (trimmedName.length < 2 || trimmedName.length > 100) {
      setError("Name must contain between 2 and 100 characters.");
      return;
    }

    if (!/^\d{10}$/.test(trimmedPhone)) {
      setError("Enter a valid 10-digit phone number.");
      return;
    }

    const token = getAuthToken();

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setSaving(true);

    const payload = {
      name: trimmedName,
      phone: trimmedPhone,
      blood_group: bloodGroup || null,
      height: height ? parseFloat(height) : null,
      weight: weight ? parseFloat(weight) : null,
      medical_conditions: medicalConditions.trim() || null,
      allergies: allergies.trim() || null,
      medications: medications.trim() || null,
      emergency_contact: emergencyContact.trim() || null,
      city: city.trim() || null,
      address: address.trim() || null,
    };

    try {
      const data = await updatePatientProfile(payload);

      setProfile(data);
      updateStateFromData(data);

      updateStoredPatient(data);
      setSuccess("Your profile has been updated successfully.");

      // Scroll to top of form smoothly to show success message
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      if (err instanceof CvdApiError && err.isAuthError) {
        clearAuthSession({ expectedToken: token });
        navigate("/login", { replace: true });
        return;
      }
      setError(err?.message || "Something went wrong.");
    } finally {
      setSaving(false);
    }
  };

  const handleLogout = () => {
    clearAuthSession();
    navigate("/login", { replace: true });
  };

  const getInitials = (patientName) => {
    if (!patientName || typeof patientName !== "string") return "P";
    const parts = patientName.trim().split(/\s+/).filter(Boolean);
    if (parts.length === 0) return "P";
    if (parts.length === 1) return parts[0].charAt(0).toUpperCase();
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
  };

  const extractEmergencyPhone = (contactText) => {
    if (!contactText || typeof contactText !== "string") return "";
    const match = contactText.match(/(\+?\d[\d\s\-().]{6,}\d)/);
    if (!match) return "";
    return match[1].replace(/[^\d+]/g, "");
  };

  const handleOpenSettings = () => {
    window.dispatchEvent(new CustomEvent("heartguard-open-settings"));
  };

  if (loading) {
    return (
      <div className="profile-loading-shell" role="status" aria-live="polite">
        <span className="sr-only">Loading your profile...</span>
        <div className="profile-skeleton-card">
          <SkeletonGroup>
            <Skeleton variant="heading" width="42%" height="32px" />
            <Skeleton width="66%" />
          </SkeletonGroup>
        </div>
        <div className="profile-skeleton-card">
          <SkeletonGroup>
            <Skeleton variant="circle" width="68px" height="68px" />
            <Skeleton variant="heading" width="38%" />
            <Skeleton width="84%" />
            <Skeleton width="58%" />
          </SkeletonGroup>
        </div>
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="profile-loading-state">
        <div className="profile-error-shell">
          <Alert
            variant="error"
            title="Unable to Load Profile"
            actions={
              <Link to="/login" className="hg-btn hg-btn--primary hg-btn--sm">
                Go to Login
              </Link>
            }
          >
            {error || "Please try logging in again."}
          </Alert>
        </div>
      </div>
    );
  }

  const patientInitials = getInitials(profile.name);
  const emergencyDialPhone = extractEmergencyPhone(emergencyContact);

  return (
    <div className="profile-container">
      {/* Unified Sidebar & Mobile Drawer */}
      <DashboardSidebar
        patient={profile}
        onLogout={handleLogout}
        activeKey="/profile"
      />

      {/* Main Content */}
      <main className="profile-main">
        <div className="profile-inner">
          <header className="profile-header">
            <div>
              <h1>Your Profile</h1>
              <p className="profile-header-subtitle">
                Personal details, baseline health metrics, and emergency contact.
              </p>
            </div>
          </header>

        {/* Status Alerts */}
        {error && (
          <Alert
            variant="error"
            className="profile-alert-spacing"
            onDismiss={() => setError("")}
          >
            {error}
          </Alert>
        )}

        {success && (
          <Alert
            variant="success"
            className="profile-alert-spacing"
            onDismiss={() => setSuccess("")}
          >
            {success}
          </Alert>
        )}

        {/* Profile Identity Card */}
        <section className="profile-identity-card">
          <div className="profile-identity-main">
            <div className="profile-avatar-circle">{patientInitials}</div>

            <div className="profile-identity-info">
              <h2>{profile.name}</h2>
              <p className="profile-account-tag">HeartGuard Member</p>
              <p className="profile-meta-email">{profile.email}</p>
            </div>
          </div>

          <div className="profile-meta-chips hg-tabular">
            <div className="meta-chip">
              <span className="chip-label">Joined</span>
              <strong className="chip-val">
                {profile.created_at
                  ? new Date(profile.created_at).toLocaleDateString("en-IN", {
                      day: "2-digit",
                      month: "short",
                      year: "numeric",
                    })
                  : "--"}
              </strong>
            </div>

            <div className="meta-chip">
              <span className="chip-label">Blood Group</span>
              <strong className="chip-val">{bloodGroup || "Not set"}</strong>
            </div>
          </div>
        </section>

        {/* Profile Edit Form */}
        <form onSubmit={handleUpdate} className="profile-edit-form">
          {/* Section 1: Personal Information */}
          <section className="profile-section-card" aria-labelledby="profile-section-personal">
            <div className="profile-section-header">
              <div className="section-icon-badge">
                <User size={18} aria-hidden="true" />
              </div>
              <div>
                <h3 id="profile-section-personal">Personal Information</h3>
              </div>
            </div>

            <div className="profile-form-grid">
              <div className="form-group">
                <label htmlFor="profile-name">
                  Full Name <span className="required-star">*</span>
                </label>
                <input
                  id="profile-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  minLength={2}
                  maxLength={100}
                  required
                  placeholder="Enter your full name"
                />
              </div>

              <div className="form-group">
                <label htmlFor="profile-phone">
                  Phone <span className="required-star">*</span>
                </label>
                <input
                  id="profile-phone"
                  type="tel"
                  className="hg-tabular"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  pattern="[0-9]{10}"
                  maxLength={10}
                  required
                  placeholder="10-digit mobile number"
                />
              </div>

              <div className="form-group">
                <label htmlFor="profile-city">City / Region</label>
                <input
                  id="profile-city"
                  type="text"
                  maxLength={100}
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="e.g. Kolkata, West Bengal"
                />
              </div>

              <div className="form-group full-width">
                <label htmlFor="profile-address">Address</label>
                <input
                  id="profile-address"
                  type="text"
                  maxLength={255}
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="Street address, apartment or landmark"
                />
              </div>
            </div>
          </section>

          {/* Section 2: Health Information */}
          <section className="profile-section-card" aria-labelledby="profile-section-health">
            <div className="profile-section-header">
              <div className="section-icon-badge icon-medical">
                <HeartPulse size={18} aria-hidden="true" />
              </div>
              <div>
                <h3 id="profile-section-health">Health Information</h3>
              </div>
            </div>

            <div className="profile-form-grid">
              <div className="form-group">
                <label htmlFor="profile-blood">Blood Group</label>
                <select
                  id="profile-blood"
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                >
                  <option value="">Select Blood Group</option>
                  {BLOOD_GROUPS.map((bg) => (
                    <option key={bg} value={bg}>
                      {bg}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label htmlFor="profile-height">Height (cm)</label>
                <input
                  id="profile-height"
                  type="number"
                  className="hg-tabular"
                  min="50"
                  max="280"
                  step="0.5"
                  value={height}
                  onChange={(e) => setHeight(e.target.value)}
                  placeholder="Example: 172"
                />
              </div>

              <div className="form-group">
                <label htmlFor="profile-weight">Weight (kg)</label>
                <input
                  id="profile-weight"
                  type="number"
                  className="hg-tabular"
                  min="15"
                  max="400"
                  step="0.5"
                  value={weight}
                  onChange={(e) => setWeight(e.target.value)}
                  placeholder="Example: 70"
                />
              </div>

              {/* Live BMI Preview Card */}
              {bmiInfo && (
                <div className={`bmi-preview-card bmi-tone-${bmiInfo.tone}`}>
                  <div className="bmi-preview-header">
                    <Activity size={16} aria-hidden="true" />
                    <span>Body Mass Index (BMI)</span>
                  </div>
                  <div className="bmi-preview-metric hg-tabular">
                    <strong className="bmi-number">{bmiInfo.value}</strong>
                    <span className="bmi-unit">kg/m²</span>
                    <span className={`bmi-pill pill-${bmiInfo.tone}`}>
                      {bmiInfo.category}
                    </span>
                  </div>
                  <p className="bmi-note hg-tabular">
                    Based on {height} cm height and {weight} kg weight.
                  </p>
                </div>
              )}

              <div className="form-group full-width">
                <label htmlFor="profile-conditions">Medical Conditions</label>
                <input
                  id="profile-conditions"
                  type="text"
                  maxLength={500}
                  value={medicalConditions}
                  onChange={(e) => setMedicalConditions(e.target.value)}
                  placeholder="e.g. Hypertension, Diabetes Type 2, Asthma"
                />
              </div>

              <div className="form-group full-width">
                <label htmlFor="profile-allergies">Allergies</label>
                <input
                  id="profile-allergies"
                  type="text"
                  maxLength={500}
                  value={allergies}
                  onChange={(e) => setAllergies(e.target.value)}
                  placeholder="e.g. Penicillin, Peanuts, Latex"
                />
              </div>

              <div className="form-group full-width">
                <label htmlFor="profile-medications">Medications</label>
                <input
                  id="profile-medications"
                  type="text"
                  maxLength={500}
                  value={medications}
                  onChange={(e) => setMedications(e.target.value)}
                  placeholder="e.g. Amlodipine 5mg daily"
                />
              </div>
            </div>
          </section>

          {/* Section 3: Emergency Contacts */}
          <section
            id="emergency-contact"
            className="profile-section-card"
            aria-labelledby="profile-section-emergency"
          >
            <div className="profile-section-header">
              <div className="section-icon-badge icon-emergency">
                <MapPin size={18} aria-hidden="true" />
              </div>
              <div>
                <h3 id="profile-section-emergency">Emergency Contacts</h3>
              </div>
            </div>

            {emergencyContact.trim() ? (
              <div className="profile-saved-emergency-card">
                <div className="profile-saved-emergency-meta">
                  <span className="profile-saved-emergency-label">Saved Emergency Contact</span>
                  <strong className="profile-saved-emergency-value">{emergencyContact}</strong>
                </div>
                <div className="profile-saved-emergency-actions">
                  {emergencyDialPhone && (
                    <a
                      href={`tel:${emergencyDialPhone}`}
                      className="hg-btn hg-btn--secondary hg-btn--sm"
                    >
                      <PhoneCall size={14} aria-hidden="true" />
                      Call Contact
                    </a>
                  )}
                  <Link to="/emergency" className="hg-btn hg-btn--ghost hg-btn--sm">
                    Emergency Page
                  </Link>
                </div>
              </div>
            ) : (
              <div className="profile-saved-emergency-card is-empty">
                <div className="profile-saved-emergency-meta">
                  <span className="profile-saved-emergency-label">No Emergency Contact Saved</span>
                  <p className="profile-saved-emergency-hint">
                    Add a caregiver or physician contact below for quick dialing here and on the Emergency page.
                  </p>
                </div>
                <div className="profile-saved-emergency-actions">
                  <Link to="/emergency" className="hg-btn hg-btn--ghost hg-btn--sm">
                    Open Emergency Locator
                  </Link>
                </div>
              </div>
            )}

            <div className="profile-form-grid">
              <div className="form-group full-width">
                <label htmlFor="profile-emergency">Caregiver / Physician Contact</label>
                <input
                  id="profile-emergency"
                  type="text"
                  maxLength={100}
                  value={emergencyContact}
                  onChange={(e) => setEmergencyContact(e.target.value)}
                  placeholder="Name & Phone (e.g. Jane - 9876543210)"
                />
              </div>
            </div>
          </section>

          {/* Form Actions */}
          <div className="profile-form-actions">
            <Button
              type="submit"
              variant="primary"
              size="lg"
              loading={saving}
              leftIcon={<Save size={18} aria-hidden="true" />}
              className="profile-save-action"
            >
              {saving ? "Saving..." : "Save Profile"}
            </Button>

            <Link to="/dashboard" className="hg-btn hg-btn--secondary hg-btn--lg profile-cancel-action">
              Cancel
            </Link>
          </div>
        </form>

        {/* Section 4: Account & Privacy Settings */}
        <section className="profile-section-card profile-account-section" aria-labelledby="profile-section-account">
          <div className="profile-section-header">
            <div className="section-icon-badge">
              <ShieldCheck size={18} aria-hidden="true" />
            </div>
            <div>
              <h3 id="profile-section-account">Account &amp; Privacy Settings</h3>
            </div>
          </div>

          <div className="profile-form-grid">
            <div className="form-group full-width">
              <label htmlFor="profile-email">Email</label>
              <input
                id="profile-email"
                type="email"
                value={profile.email}
                disabled
                title="Email cannot be changed"
                className="input-disabled"
              />
              <span className="input-hint">
                <Lock size={12} aria-hidden="true" style={{ display: "inline", marginRight: "4px" }} />
                Login email stays locked for security.
              </span>
            </div>
          </div>

          <div className="profile-privacy-notice">
            <div className="privacy-icon">
              <ShieldCheck size={20} aria-hidden="true" />
            </div>
            <div>
              <h4>Privacy &amp; Data Protection</h4>
              <p>
                Your personal health information stays private to your account and is never sold or shared with advertisers.
              </p>
            </div>
          </div>

          <div className="profile-account-actions-row">
            <button
              type="button"
              className="hg-btn hg-btn--secondary hg-btn--md"
              onClick={handleOpenSettings}
            >
              <SlidersHorizontal size={16} aria-hidden="true" />
              App Preferences
            </button>

            <button
              type="button"
              className="hg-btn hg-btn--ghost hg-btn--md profile-logout-btn"
              onClick={handleLogout}
            >
              <LogOut size={16} aria-hidden="true" />
              Logout
            </button>
          </div>
        </section>

        <footer className="profile-footer">
          © 2026 HeartGuard AI | Your Health, Our Priority
        </footer>
        </div>
      </main>
    </div>
  );
}

export default Profile;
