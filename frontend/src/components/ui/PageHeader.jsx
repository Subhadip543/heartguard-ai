import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import "./ui.css";

function PageHeader({
  eyebrow,
  title,
  description,
  badge = null,
  actions = null,
  backLink = null,
  className = "",
  children,
}) {
  return (
    <header className={`hg-page-header ${className}`.trim()}>
      <div className="hg-page-header__lead">
        {backLink && (
          <Link to={backLink.to} className="hg-page-header__back">
            <ArrowLeft size={14} aria-hidden="true" />
            <span>{backLink.label}</span>
          </Link>
        )}

        {(eyebrow || badge) && (
          <div className="hg-page-header__eyebrow-row">
            {eyebrow && (
              <span className="hg-page-header__eyebrow">{eyebrow}</span>
            )}
            {badge}
          </div>
        )}

        {title && <h1 className="hg-page-header__title">{title}</h1>}
        {description && (
          <p className="hg-page-header__description">{description}</p>
        )}
        {children}
      </div>

      {actions && <div className="hg-page-header__actions">{actions}</div>}
    </header>
  );
}

export default PageHeader;
