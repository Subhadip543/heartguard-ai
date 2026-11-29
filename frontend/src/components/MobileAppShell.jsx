import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Home,
  LayoutDashboard,
  Activity,
  LifeBuoy,
  Grid2x2,
  User,
  History,
  Stethoscope,
  Bot,
  AlertTriangle,
  Sparkles,
  HeartHandshake,
  ClipboardList,
  Settings,
  LogOut,
  LogIn,
  X,
} from "lucide-react";
import BrandMark from "./BrandMark";
import { useAuth } from "../context/useAuth";
import "./MobileAppShell.css";

const PAGE_TITLES = {
  "/": "HeartGuard AI",
  "/dashboard": "Dashboard",
  "/assessment": "Assessment",
  "/result": "Result",
  "/history": "History",
  "/profile": "Profile",
  "/find-doctors": "Find Doctors",
  "/heart-resources": "Lifeline",
  "/emergency": "Emergency",
  "/heart-assistant": "AI Assistant",
  "/health-awareness": "Awareness",
  "/live-health": "Live Monitor",
  "/doctor-dashboard": "Clinician",
  "/login": "Sign In",
  "/register": "Create Account",
  "/forgot-password": "Reset Password",
  "/reset-password": "New Password",
};

const AUTH_ROUTES = new Set([
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
]);

const SECONDARY_ROUTES = new Set([
  "/history",
  "/find-doctors",
  "/heart-assistant",
  "/emergency",
  "/health-awareness",
  "/live-health",
  "/doctor-dashboard",
  "/profile",
  "/result",
]);

function formatSessionSummary(isAuthenticated, patient) {
  if (!isAuthenticated) {
    return { isAuthenticated: false, name: "Patient", identifier: "", role: "" };
  }
  const rawEmail = patient?.email || "";
  const handle = rawEmail ? `@${rawEmail.split("@")[0]}` : "";
  const shortId = patient?.id ? `ID #${patient.id}` : handle;
  return {
    isAuthenticated: true,
    name: patient?.name || patient?.full_name || "Patient",
    identifier: shortId,
    role: patient?.role || "",
  };
}

export default function MobileAppShell() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { isAuthenticated, patient, clearAuthSession } = useAuth();

  const normalizedPath =
    pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;

  const [menuState, setMenuState] = useState({
    path: normalizedPath,
    account: false,
    more: false,
  });

  const accountRef = useRef(null);
  const isAuthPage = AUTH_ROUTES.has(normalizedPath);
  const pageTitle = PAGE_TITLES[normalizedPath] || "HeartGuard AI";

  const accountOpen = menuState.path === normalizedPath && menuState.account;
  const moreOpen = menuState.path === normalizedPath && menuState.more;
  const setAccountOpen = (next) => {
    setMenuState((prev) => {
      const current = prev.path === normalizedPath ? prev.account : false;
      const resolved = typeof next === "function" ? next(current) : next;
      return { path: normalizedPath, account: resolved, more: false };
    });
  };
  const setMoreOpen = (next) => {
    setMenuState((prev) => {
      const current = prev.path === normalizedPath ? prev.more : false;
      const resolved = typeof next === "function" ? next(current) : next;
      return { path: normalizedPath, account: false, more: resolved };
    });
  };
  const toggleAccountMenu = () => {
    setMenuState((prev) => {
      const current = prev.path === normalizedPath ? prev.account : false;
      return { path: normalizedPath, account: !current, more: false };
    });
  };
  const toggleMoreSheet = () => {
    setMenuState((prev) => {
      const current = prev.path === normalizedPath ? prev.more : false;
      return { path: normalizedPath, account: false, more: !current };
    });
  };

  const session = formatSessionSummary(isAuthenticated, patient);

  // Lock body scroll cleanly while the secondary "More" navigation sheet is open
  useEffect(() => {
    if (!moreOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [moreOpen]);

  // Toggle body classes so global CSS cleanly reserves mobile top/bottom safe spacing
  useEffect(() => {
    document.body.classList.add("hg-has-mobile-shell");
    if (isAuthPage) {
      document.body.classList.add("hg-mobile-auth-route");
    } else {
      document.body.classList.remove("hg-mobile-auth-route");
    }
    return () => {
      document.body.classList.remove("hg-has-mobile-shell");
      document.body.classList.remove("hg-mobile-auth-route");
    };
  }, [isAuthPage]);

  // Close popovers on Escape or outside click
  useEffect(() => {
    if (!accountOpen && !moreOpen) return;
    const closeMenus = () => {
      setMenuState((prev) => ({ ...prev, account: false, more: false }));
    };
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        closeMenus();
      }
    };
    const onPointerDown = (e) => {
      if (accountOpen && accountRef.current && !accountRef.current.contains(e.target)) {
        closeMenus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("touchstart", onPointerDown, { passive: true });
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("touchstart", onPointerDown);
    };
  }, [accountOpen, moreOpen]);

  const handleOpenSettings = () => {
    setAccountOpen(false);
    setMoreOpen(false);
    window.dispatchEvent(
      new CustomEvent("heartguard-open-settings", { detail: { side: "right" } })
    );
  };

  const handleLogout = () => {
    clearAuthSession();
    setMenuState({ path: "/login", account: false, more: false });
    navigate("/login", { replace: true });
  };

  const isDoctor =
    typeof session.role === "string" &&
    (session.role.toLowerCase().includes("doctor") ||
      session.role.toLowerCase().includes("clinician"));

  const moreActive = moreOpen || SECONDARY_ROUTES.has(normalizedPath);

  return (
    <div className="hg-mobile-shell">
      {/* Shared Mobile Top App Bar (<= 767px) */}
      <header className="hg-mobile-topbar" aria-label="Mobile application bar">
        <Link
          to="/"
          className="hg-mobile-topbar-brand"
          aria-label="HeartGuard AI Home"
        >
          <span className="hg-mobile-brand-mark" aria-hidden="true">
            <BrandMark size={19} />
          </span>
        </Link>

        <div className="hg-mobile-topbar-title">{pageTitle}</div>

        <div className="hg-mobile-topbar-right" ref={accountRef}>
          <button
            type="button"
            className={`hg-mobile-profile-btn ${accountOpen ? "is-open" : ""}`}
            onClick={toggleAccountMenu}
            aria-label={session.isAuthenticated ? "Toggle account menu" : "Toggle profile menu"}
            aria-expanded={accountOpen}
            aria-haspopup="menu"
          >
            <User size={18} strokeWidth={2.1} aria-hidden="true" />
          </button>

          {accountOpen && (
            <div className="hg-mobile-account-menu" role="menu" aria-label="Account menu">
              <div className="hg-account-menu-head">
                <div className="hg-account-avatar-mini" aria-hidden="true">
                  <User size={16} />
                </div>
                <div className="hg-account-menu-meta">
                  <strong>{session.isAuthenticated ? session.name : "Guest Visitor"}</strong>
                  {session.isAuthenticated && session.identifier ? (
                    <span className="hg-tabular">{session.identifier}</span>
                  ) : (
                    <span>Guest</span>
                  )}
                </div>
              </div>

              <div className="hg-account-menu-divider" />

              {session.isAuthenticated ? (
                <Link
                  to="/profile"
                  className="hg-account-menu-item"
                  role="menuitem"
                  onClick={() => setAccountOpen(false)}
                >
                  <User size={15} aria-hidden="true" />
                  <span>My Profile</span>
                </Link>
              ) : (
                <Link
                  to="/login"
                  className="hg-account-menu-item"
                  role="menuitem"
                  onClick={() => setAccountOpen(false)}
                >
                  <LogIn size={15} aria-hidden="true" />
                  <span>Sign In</span>
                </Link>
              )}

              <button
                type="button"
                className="hg-account-menu-item"
                role="menuitem"
                onClick={handleOpenSettings}
              >
                <Settings size={15} aria-hidden="true" />
                <span>Settings</span>
              </button>

              {session.isAuthenticated && (
                <>
                  <div className="hg-account-menu-divider" />
                  <button
                    type="button"
                    className="hg-account-menu-item is-danger"
                    role="menuitem"
                    onClick={handleLogout}
                  >
                    <LogOut size={15} aria-hidden="true" />
                    <span>Logout</span>
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </header>

      {/* Secondary Destinations Sheet ("More") */}
      {!isAuthPage && moreOpen && (
        <div
          className="hg-mobile-more-backdrop"
          onClick={() => setMoreOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label="More destinations"
        >
          <div
            className="hg-mobile-more-sheet"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="hg-more-sheet-header">
              <span>Explore HeartGuard</span>
              <button
                type="button"
                className="hg-more-sheet-close"
                onClick={() => setMoreOpen(false)}
                aria-label="Close navigation sheet"
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>

            <div className="hg-more-sheet-grid">
              <Link
                to="/history"
                className={`hg-more-tile ${normalizedPath === "/history" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/history" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <History size={18} aria-hidden="true" />
                <span>History</span>
              </Link>
              <Link
                to="/find-doctors"
                className={`hg-more-tile ${normalizedPath === "/find-doctors" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/find-doctors" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <Stethoscope size={18} aria-hidden="true" />
                <span>Find Doctors</span>
              </Link>
              <Link
                to="/heart-assistant"
                className={`hg-more-tile ${normalizedPath === "/heart-assistant" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/heart-assistant" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <Bot size={18} aria-hidden="true" />
                <span>AI Assistant</span>
              </Link>
              <Link
                to="/emergency"
                className={`hg-more-tile is-danger ${normalizedPath === "/emergency" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/emergency" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <AlertTriangle size={18} aria-hidden="true" />
                <span>Emergency</span>
              </Link>
              <Link
                to="/health-awareness"
                className={`hg-more-tile ${normalizedPath === "/health-awareness" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/health-awareness" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <Sparkles size={18} aria-hidden="true" />
                <span>Awareness</span>
              </Link>
              <Link
                to="/live-health"
                className={`hg-more-tile ${normalizedPath === "/live-health" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/live-health" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <HeartHandshake size={18} aria-hidden="true" />
                <span>Live Monitor</span>
              </Link>
              {isDoctor && (
                <Link
                  to="/doctor-dashboard"
                  className={`hg-more-tile ${normalizedPath === "/doctor-dashboard" ? "is-active" : ""}`}
                  aria-current={normalizedPath === "/doctor-dashboard" ? "page" : undefined}
                  onClick={() => setMoreOpen(false)}
                >
                  <ClipboardList size={18} aria-hidden="true" />
                  <span>Clinician</span>
                </Link>
              )}
              <Link
                to={session.isAuthenticated ? "/profile" : "/login"}
                className={`hg-more-tile ${normalizedPath === "/profile" ? "is-active" : ""}`}
                aria-current={normalizedPath === "/profile" ? "page" : undefined}
                onClick={() => setMoreOpen(false)}
              >
                <User size={18} aria-hidden="true" />
                <span>{session.isAuthenticated ? "Profile" : "Sign In"}</span>
              </Link>
              <button type="button" className="hg-more-tile" onClick={handleOpenSettings}>
                <Settings size={18} aria-hidden="true" />
                <span>Settings</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Fixed App Bottom Navigation Bar (hidden on Auth routes) */}
      {!isAuthPage && (
        <nav className="hg-mobile-bottom-nav" aria-label="Primary mobile navigation">
          <Link
            to="/"
            className={`hg-bottom-nav-item ${normalizedPath === "/" ? "is-active" : ""}`}
            aria-current={normalizedPath === "/" ? "page" : undefined}
          >
            <Home size={20} strokeWidth={normalizedPath === "/" ? 2.3 : 1.9} aria-hidden="true" />
            <span>Home</span>
          </Link>

          <Link
            to="/dashboard"
            className={`hg-bottom-nav-item ${normalizedPath === "/dashboard" ? "is-active" : ""}`}
            aria-current={normalizedPath === "/dashboard" ? "page" : undefined}
          >
            <LayoutDashboard size={20} strokeWidth={normalizedPath === "/dashboard" ? 2.3 : 1.9} aria-hidden="true" />
            <span>Dashboard</span>
          </Link>

          <Link
            to="/assessment"
            className={`hg-bottom-nav-item ${normalizedPath === "/assessment" ? "is-active" : ""}`}
            aria-current={normalizedPath === "/assessment" ? "page" : undefined}
          >
            <Activity size={20} strokeWidth={normalizedPath === "/assessment" ? 2.3 : 1.9} aria-hidden="true" />
            <span>Assess</span>
          </Link>

          <Link
            to="/heart-resources"
            className={`hg-bottom-nav-item ${normalizedPath === "/heart-resources" ? "is-active" : ""}`}
            aria-current={normalizedPath === "/heart-resources" ? "page" : undefined}
          >
            <LifeBuoy size={20} strokeWidth={normalizedPath === "/heart-resources" ? 2.3 : 1.9} aria-hidden="true" />
            <span>Lifeline</span>
          </Link>

          <button
            type="button"
            className={`hg-bottom-nav-item ${moreActive ? "is-active" : ""}`}
            onClick={toggleMoreSheet}
            aria-label="More destinations"
            aria-expanded={moreOpen}
          >
            <Grid2x2 size={20} strokeWidth={moreActive ? 2.3 : 1.9} aria-hidden="true" />
            <span>More</span>
          </button>
        </nav>
      )}
    </div>
  );
}
