import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import BrandMark from "../components/BrandMark";
import "./Auth.css";

function AuthLayout({
  backTo = "/",
  backLabel = "Back to Home",
  children,
}) {
  return (
    <main className="hg-auth-page">
      <div className="hg-auth-backdrop" aria-hidden="true">
        <span className="hg-auth-orb hg-auth-orb--one" />
        <span className="hg-auth-orb hg-auth-orb--two" />
        <svg
          className="hg-auth-wave"
          viewBox="0 0 1200 220"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M0 130 C 180 60, 360 190, 560 120 C 740 55, 920 175, 1200 95"
            stroke="currentColor"
            strokeWidth="1.5"
          />
          <path
            d="M0 165 C 210 95, 420 210, 620 140 C 820 75, 1000 190, 1200 125"
            stroke="currentColor"
            strokeWidth="1"
            opacity="0.6"
          />
        </svg>
      </div>

      <div className="hg-auth-shell">
        <section className="hg-auth-panel">
          <div className="hg-auth-top-bar">
            <Link to="/" className="hg-auth-brand">
              <span className="hg-auth-brand__mark" aria-hidden="true">
                <BrandMark size={19} />
              </span>
              <span>HeartGuard AI</span>
            </Link>

            <Link
              to={backTo}
              className={`hg-auth-back ${backTo === "/" ? "hg-auth-back--desktop-only" : ""}`}
            >
              <ArrowLeft size={14} aria-hidden="true" />
              <span>{backLabel}</span>
            </Link>
          </div>

          <div className="hg-auth-card">{children}</div>
        </section>
      </div>
    </main>
  );
}

export default AuthLayout;
