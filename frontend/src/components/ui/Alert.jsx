import {
  Info,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  X,
} from "lucide-react";
import "./ui.css";

const DEFAULT_ICONS = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: AlertCircle,
  neutral: Info,
};

function Alert({
  variant = "info",
  title,
  icon = null,
  actions = null,
  onDismiss = null,
  className = "",
  children,
  ...rest
}) {
  const DefaultIcon = DEFAULT_ICONS[variant] || Info;
  const role = variant === "error" || variant === "warning" ? "alert" : "status";

  return (
    <div
      className={`hg-alert hg-alert--${variant} ${className}`.trim()}
      role={role}
      {...rest}
    >
      <span className="hg-alert__icon" aria-hidden="true">
        {icon || <DefaultIcon size={18} />}
      </span>

      <div className="hg-alert__body">
        {title && <h4 className="hg-alert__title">{title}</h4>}
        {children && <div className="hg-alert__content">{children}</div>}
        {actions && <div className="hg-alert__actions">{actions}</div>}
      </div>

      {onDismiss && (
        <button
          type="button"
          className="hg-alert__dismiss"
          onClick={onDismiss}
          aria-label="Dismiss alert"
        >
          <X size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export default Alert;
