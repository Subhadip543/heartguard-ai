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

function readStoredSession() {
  try {
    const token = sessionStorage.getItem("heartcareToken");
    const rawPatient = sessionStorage.getItem("heartcarePatient");
    const patient = rawPatient ? JSON.parse(rawPatient) : null;
    const rawEmail = patient?.email || "";
    const handle = rawEmail ? `@${rawEmail.split("@")[0]}` : "";
    const shortId = patient?.id ? `ID #${patient.id}` : handle;
    return {
      isAuthenticated: Boolean(token),
      name: patient?.name || patient?.full_name || "Patient",
      identifier: shortId,
      role: patient?.role || "",
    };
  } catch {
    return { isAuthenticated: false, name: "Patient", identifier: "", role: "" };
  }
}

export default function MobileAppShell() {
  const { pathname } = useLocation();
  const navigate = useNavigate();

  const normalizedPath =
    pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;

  const [menuState, setMenuState] = useState({
    path: normalizedPath,
    account: false,
    more: false,
  });
  const [sessionTick, setSessionTick] = useState(0);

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

  // Re-read sessionStorage dynamically whenever pathname or storage/focus ticks
  const session = sessionTick >= 0 ? readStoredSession() : readStoredSession();

  useEffect(() => {
    const syncSession = () => setSessionTick((t) => t + 1);
    window.addEventListener("storage", syncSession);
    window.addEventListener("focus", syncSession);
    return () => {
      window.removeEventListener("storage", syncSession);
      window.removeEventListener("focus", syncSession);
    };
  }, []);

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
    sessionStorage.removeItem("heartcareToken");
    sessionStorage.removeItem("heartcarePatient");
    sessionStorage.removeItem("heartcareLoggedIn");
    setSessionTick((t) => t + 1);
    setMenuState({ path: "/login", account: false, more: false });
    navigate("/login");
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
              <Link to="/history" className="hg-more-tile" onClick={() => setMoreOpen(false)}>
                <History size={18} aria-hidden="true" />
                <span>History</span>
              </Link>
              <Link to="/find-doctors" className="hg-more-tile" onClick={() => setMoreOpen(false)}>
                <Stethoscope size={18} aria-hidden="true" />
                <span>Find Doctors</span>
              </Link>
              <Link to="/heart-assistant" className="hg-more-tile" onClick={() => setMoreOpen(false)}>
                <Bot size={18} aria-hidden="true" />
                <span>AI Assistant</span>
              </Link>
              <Link to="/emergency" className="hg-more-tile is-danger" onClick={() => setMoreOpen(false)}>
                <AlertTriangle size={18} aria-hidden="true" />
                <span>Emergency</span>
              </Link>
              <Link to="/health-awareness" className="hg-more-tile" onClick={() => setMoreOpen(false)}>
                <Sparkles size={18} aria-hidden="true" />
                <span>Awareness</span>
              </Link>
              <Link to="/live-health" className="hg-more-tile" onClick={() => setMoreOpen(false)}>
                <HeartHandshake size={18} aria-hidden="true" />
                <span>Live Monitor</span>
              </Link>
              {isDoctor && (
                <Link to="/doctor-dashboard" className="hg-more-tile" onClick={() => setMoreOpen(false)}>
                  <ClipboardList size={18} aria-hidden="true" />
                  <span>Clinician</span>
                </Link>
              )}
              <Link
                to={session.isAuthenticated ? "/profile" : "/login"}
                className="hg-more-tile"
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
