import { ChevronDown, ChevronUp } from "lucide-react";
import "./ViewMoreControl.css";

/**
 * Shared compact View more / Show less action bar for progressively disclosed lists.
 */
function ViewMoreControl({
  canToggle,
  isExpanded,
  remainingCount,
  onToggle,
  itemLabel = "items",
  className = "",
}) {
  if (!canToggle) return null;

  return (
    <div className={`hg-view-more-bar ${className}`.trim()}>
      <button
        type="button"
        className="hg-view-more-btn"
        onClick={onToggle}
        aria-expanded={isExpanded}
      >
        {isExpanded ? (
          <>
            <ChevronUp size={16} aria-hidden="true" />
            <span>Show less</span>
          </>
        ) : (
          <>
            <ChevronDown size={16} aria-hidden="true" />
            <span>
              View more ({remainingCount} more {itemLabel})
            </span>
          </>
        )}
      </button>
    </div>
  );
}

export default ViewMoreControl;
