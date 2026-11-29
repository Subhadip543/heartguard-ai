import { isValidElement } from "react";
import { Inbox } from "lucide-react";
import "./ui.css";

function EmptyState({
  icon = Inbox,
  title,
  description,
  action = null,
  secondaryAction = null,
  compact = false,
  className = "",
}) {
  const IconComponent = isValidElement(icon) ? null : icon || Inbox;

  return (
    <div
      className={`hg-empty-state ${compact ? "hg-empty-state--compact" : ""} ${className}`.trim()}
    >
      <div className="hg-empty-state__icon" aria-hidden="true">
        {IconComponent ? <IconComponent size={24} /> : icon}
      </div>

      {title && <h3 className="hg-empty-state__title">{title}</h3>}
      {description && (
        <p className="hg-empty-state__description">{description}</p>
      )}

      {(action || secondaryAction) && (
        <div className="hg-empty-state__actions">
          {action}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}

export default EmptyState;
