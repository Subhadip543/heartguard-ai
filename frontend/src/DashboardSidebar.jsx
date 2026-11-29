import { useState, useEffect, useCallback, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Home,
  LayoutDashboard,
  HeartPulse,
  History as HistoryIcon,
  Sparkles,
  Stethoscope,
  Bot,
  LifeBuoy,
  Activity,
  AlertTriangle,
  Settings,
  LogOut,
  LogIn,
  X,
  ClipboardList,
} from "lucide-react";
import BrandMark from "./components/BrandMark";
import "./DashboardSidebar.css";

const OVERVIEW_NAV_ITEMS = [
  { path: "/", label: "Home", icon: Home },
  { path: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
];

const HEALTH_NAV_ITEMS = [
  { path: "/assessment", label: "Heart Assessment", icon: HeartPulse },
  { path: "/history", label: "Assessment History", icon: HistoryIcon },
  { path: "/health-awareness", label: "Health Awareness", icon: Sparkles },
  { path: "/heart-resources", label: "Lifeline", icon: LifeBuoy },
];

const SERVICES_NAV_ITEMS = [
  { path: "/find-doctors", label: "Find Doctors", icon: Stethoscope },
  { path: "/emergency", label: "Emergency Support", icon: AlertTriangle, danger: true },
  { path: "/heart-assistant", label: "AI Heart Assistant", icon: Bot },
];

const MONITORING_NAV_ITEMS = [
  { path: "/live-health", label: "Live Health Monitoring", icon: Activity },
];

const DOCTOR_NAV_ITEMS = [
  { path: "/doctor-dashboard", label: "Doctor Dashboard", icon: ClipboardList },
];

export default function DashboardSidebar({ patient: patientProp, onLogout, activeKey }) {
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [isDesktopCollapsed, setIsDesktopCollapsed] = useState(() => {
    try {
      return localStorage.getItem("heartguard_sidebar_collapsed") === "true";
    } catch {
      return false;
    }
  });

  const location = useLocation();
  const navigate = useNavigate();
  const mobileToggleRef = useRef(null);
  const drawerCloseRef = useRef(null);
  const wasMobileOpenRef = useRef(false);

  // Resolve patient from props or sessionStorage fallback
  let patient = patientProp;
  let hasToken = false;
  try {
    hasToken = Boolean(sessionStorage.getItem("heartcareToken"));
    if (!patient) {
      const stored = sessionStorage.getItem("heartcarePatient");
      if (stored) {
        patient = JSON.parse(stored);
      }
    }
  } catch {
    patient = null;
  }

  const isDoctorRole = patient?.role === "doctor";
  const patientName = patient?.name || (hasToken ? "Patient" : "Guest User");
  const patientEmail = patient?.email || (hasToken ? "" : "Explore patient features");

  const getInitials = (name) => {
    if (!name || typeof name !== "string") return "P";
    const parts = name.trim().split(/\s+/).filter(Boolean);
    if (parts.length === 0) return "P";
    if (parts.length === 1) return parts[0].charAt(0).toUpperCase();
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
  };
  const patientInitials = getInitials(patientName);

  // Close mobile drawer on route changes during render without cascading effect
  const [lastPath, setLastPath] = useState(location.pathname);
  if (location.pathname !== lastPath) {
    setLastPath(location.pathname);
    setIsMobileOpen(false);
  }

  // Synchronize data-sidebar-collapsed on documentElement for stationary layout
  useEffect(() => {
    document.documentElement.setAttribute(
      "data-sidebar-collapsed",
      String(isDesktopCollapsed)
    );
  }, [isDesktopCollapsed]);

  // Mark body while sidebar shell is mounted so mobile header consolidates controls
  useEffect(() => {
    document.body.classList.add("hg-has-sidebar-shell");
    return () => {
      document.body.classList.remove("hg-has-sidebar-shell");
    };
  }, []);

  // Close mobile drawer automatically when resizing into desktop layout
  useEffect(() => {
    const mediaQuery = window.matchMedia("(min-width: 769px)");
    const handleViewportChange = (event) => {
      if (event.matches) {
        setIsMobileOpen(false);
      }
    };
    mediaQuery.addEventListener("change", handleViewportChange);
    return () => mediaQuery.removeEventListener("change", handleViewportChange);
  }, []);

  const toggleDesktopSidebar = useCallback((e) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    setIsDesktopCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("heartguard_sidebar_collapsed", String(next));
      } catch {
        // ignore storage errors
      }
      window.dispatchEvent(
        new CustomEvent("heartguard-sidebar-toggle", { detail: { collapsed: next } })
      );
      return next;
    });
  }, []);

  useEffect(() => {
    const handleToggle = (e) => {
      if (e.detail && typeof e.detail.collapsed === "boolean") {
        setIsDesktopCollapsed(e.detail.collapsed);
      }
    };
    const handleStorage = (e) => {
      if (e.key === "heartguard_sidebar_collapsed") {
        setIsDesktopCollapsed(e.newValue === "true");
      }
    };

    window.addEventListener("heartguard-sidebar-toggle", handleToggle);
    window.addEventListener("storage", handleStorage);
    return () => {
      window.removeEventListener("heartguard-sidebar-toggle", handleToggle);
      window.removeEventListener("storage", handleStorage);
    };
  }, []);

  // Lock body scroll & manage drawer focus cleanly
  useEffect(() => {
    if (isMobileOpen) {
      document.body.style.overflow = "hidden";
      wasMobileOpenRef.current = true;
      const timer = setTimeout(() => {
        drawerCloseRef.current?.focus();
      }, 20);
      return () => {
        clearTimeout(timer);
        document.body.style.overflow = "";
      };
    }

    document.body.style.overflow = "";
    if (wasMobileOpenRef.current) {
      wasMobileOpenRef.current = false;
      mobileToggleRef.current?.focus();
    }
    return undefined;
  }, [isMobileOpen]);

  // Handle ESC key to close drawer
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape" && isMobileOpen) {
        setIsMobileOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileOpen]);

  const handleLogoutClick = (e) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    setIsMobileOpen(false);
    if (onLogout) {
      onLogout();
    } else {
      sessionStorage.removeItem("heartcareToken");
      sessionStorage.removeItem("heartcarePatient");
      navigate("/login", { replace: true });
    }
  };

  const handleLinkClick = () => {
    setIsMobileOpen(false);
  };

  const handleOpenSettings = (e) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    setIsMobileOpen(false);
    window.dispatchEvent(
      new CustomEvent("heartguard-open-settings", { detail: { side: "left" } })
    );
  };

  const handleSkipToMain = (e) => {
    e.preventDefault();
    const mainEl = document.querySelector("main");
    if (mainEl) {
      if (!mainEl.hasAttribute("tabindex")) {
        mainEl.setAttribute("tabindex", "-1");
      }
      mainEl.focus({ preventScroll: false });
      mainEl.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const isCurrentActive = (path) => {
    if (activeKey) {
      return activeKey === path;
    }
    if (path === "/") {
      return location.pathname === "/";
    }
    if (path === "/dashboard") {
      return location.pathname === "/dashboard";
    }
    return location.pathname.startsWith(path);
  };

  const isProfileActive = isCurrentActive("/profile");

  const renderNavGroup = (label, items) => (
    <div className="nav-section-group">
      <div className="nav-section-label">{label}</div>
      {items.map((item) => {
        const Icon = item.icon;
        const active = isCurrentActive(item.path);

        return (
          <Link
            key={item.path}
            to={item.path}
            className={`dashboard-nav-item ${active ? "active" : ""} ${
              item.danger ? "item-danger" : ""
            }`}
            onClick={handleLinkClick}
            title={isDesktopCollapsed ? item.label : undefined}
            aria-label={item.label}
            aria-current={active ? "page" : undefined}
          >
            <span className="nav-icon-wrapper" aria-hidden="true">
              <Icon size={18} />
            </span>
            <span className="nav-label">{item.label}</span>
            {active && <span className="nav-active-pill" aria-hidden="true" />}
          </Link>
        );
      })}
    </div>
  );

  return (
    <>
      <a
        href="#main-content"
        className="hg-skip-link"
        onClick={handleSkipToMain}
      >
        Skip to main content
      </a>

      {/* Mobile Top Application Header (<= 768px): Hamburger Left + Logo Icon Right */}
      <header className="dashboard-mobile-header" aria-label="Application header">
        <button
          ref={mobileToggleRef}
          type="button"
          className={`dashboard-mobile-toggle ${isMobileOpen ? "is-open" : ""}`}
          onClick={(e) => {
            e.stopPropagation();
            setIsMobileOpen((prev) => !prev);
          }}
          aria-label={isMobileOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={isMobileOpen}
          aria-controls="dashboard-sidebar-drawer"
        >
          <span className="hg-hamburger" aria-hidden="true">
            <span className="hg-hamburger-bar" />
            <span className="hg-hamburger-bar" />
            <span className="hg-hamburger-bar" />
          </span>
        </button>

        <Link
          to="/"
          className="dashboard-mobile-brand"
          aria-label="HeartGuard AI Home"
          onClick={handleLinkClick}
        >
          <span className="dashboard-brand-icon" aria-hidden="true">
            <BrandMark size={20} />
          </span>
        </Link>
      </header>

      {/* Backdrop for mobile drawer */}
      {isMobileOpen && (
        <div
          className="dashboard-sidebar-backdrop"
          onClick={() => setIsMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Main Stationary Sidebar (Desktop Fixed / Mobile Drawer) */}
      <aside
        id="dashboard-sidebar-drawer"
        className={`dashboard-sidebar-component ${
          isDesktopCollapsed ? "desktop-collapsed" : ""
        } ${isMobileOpen ? "mobile-open" : ""}`}
        aria-label={isDoctorRole ? "Clinician navigation" : "Application navigation"}
      >
        {/* Sidebar Header & Brand: Hamburger Collapse Left + HeartGuard Identity Right */}
        <div className="dashboard-sidebar-header">
          <div className="sidebar-header-controls">
            <button
              type="button"
              className={`dashboard-sidebar-collapse-btn ${isDesktopCollapsed ? "is-collapsed" : "is-expanded"}`}
              onClick={toggleDesktopSidebar}
              title={isDesktopCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              aria-label={isDesktopCollapsed ? "Expand navigation sidebar" : "Collapse navigation sidebar"}
              aria-expanded={!isDesktopCollapsed}
            >
              <span className="hg-sidebar-hamburger" aria-hidden="true">
                <span className="hg-sidebar-hamburger-bar" />
                <span className="hg-sidebar-hamburger-bar" />
                <span className="hg-sidebar-hamburger-bar" />
              </span>
            </button>

            <button
              ref={drawerCloseRef}
              type="button"
              className="dashboard-drawer-close"
              onClick={() => setIsMobileOpen(false)}
              aria-label="Close navigation menu"
            >
              <X size={20} aria-hidden="true" />
            </button>
          </div>

          <Link to="/" className="dashboard-sidebar-brand dashboard-sidebar-brand--right" onClick={handleLinkClick}>
            <div className="dashboard-brand-text">
              <h2>HeartGuard AI</h2>
              <span>{isDoctorRole ? "Clinician Portal" : "Clinical Suite"}</span>
            </div>
            <div className="dashboard-brand-icon" aria-hidden="true">
              <BrandMark size={20} />
            </div>
          </Link>
        </div>

        {/* Scrollable Navigation Groups */}
        <nav className="dashboard-sidebar-nav" aria-label="Primary navigation">
          {renderNavGroup("Overview", OVERVIEW_NAV_ITEMS)}
          {renderNavGroup("Health", HEALTH_NAV_ITEMS)}
          {renderNavGroup("Services", SERVICES_NAV_ITEMS)}
          {renderNavGroup("Monitoring", MONITORING_NAV_ITEMS)}
          {isDoctorRole && renderNavGroup("Clinician", DOCTOR_NAV_ITEMS)}
        </nav>

        {/* Bottom Section: Account, Settings & Auth */}
        <div className="dashboard-sidebar-footer">
          <div className="nav-section-label">Account</div>

          <Link
            to={hasToken ? "/profile" : "/login"}
            className={`dashboard-account-patient-row ${isProfileActive ? "active" : ""}`}
            onClick={handleLinkClick}
            title={hasToken ? "Manage Profile & Medical Records" : "Sign in to your account"}
            aria-label={hasToken ? `Profile: ${patientName}` : "Sign in"}
            aria-current={isProfileActive ? "page" : undefined}
          >
            <div className="account-avatar-circle" aria-hidden="true">
              {patientInitials}
            </div>
            <div className="account-patient-meta">
              <span className="account-patient-name">{patientName}</span>
              {patientEmail && <span className="account-patient-email">{patientEmail}</span>}
            </div>
            {isProfileActive && <span className="nav-active-pill" aria-hidden="true" />}
          </Link>

          <button
            type="button"
            className="dashboard-nav-item dashboard-settings-item"
            onClick={handleOpenSettings}
            title="Settings"
            aria-label="Open Settings"
          >
            <span className="nav-icon-wrapper" aria-hidden="true">
              <Settings size={18} />
            </span>
            <span className="nav-label">Settings</span>
          </button>

          {hasToken ? (
            <button
              type="button"
              className="dashboard-logout-button"
              onClick={handleLogoutClick}
              title="Logout"
              aria-label="Log out of account"
            >
              <LogOut size={18} aria-hidden="true" />
              <span>Logout</span>
            </button>
          ) : (
            <Link
              to="/login"
              className="dashboard-login-button"
              onClick={handleLinkClick}
              title="Sign In"
            >
              <LogIn size={18} aria-hidden="true" />
              <span>Sign In</span>
            </Link>
          )}
        </div>
      </aside>
    </>
  );
}
