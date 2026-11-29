import { useEffect, useState } from "react";

/**
 * Reusable progressive disclosure hook for long lists across mobile and desktop.
 * Automatically resets collapse state when resetKey changes (e.g. filters or searches).
 */
export function useProgressiveList(
  items = [],
  { mobileInitial = 3, desktopInitial = 6, breakpoint = 768, resetKey = "" } = {}
) {
  const [isMobile, setIsMobile] = useState(() => {
    if (typeof window === "undefined") return false;
    return window.innerWidth < breakpoint;
  });
  const [expandedForKey, setExpandedForKey] = useState(null);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return undefined;
    }
    const mq = window.matchMedia(`(max-width: ${breakpoint - 1}px)`);
    const update = (e) => setIsMobile(Boolean(e.matches));
    update(mq);
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, [breakpoint]);

  const initialLimit = isMobile ? mobileInitial : desktopInitial;
  const isExpanded = expandedForKey === resetKey;
  const visibleItems = isExpanded ? items : items.slice(0, initialLimit);
  const canToggle = items.length > initialLimit;
  const remainingCount = Math.max(0, items.length - visibleItems.length);

  const toggleExpanded = () => {
    setExpandedForKey((prev) => (prev === resetKey ? null : resetKey));
  };

  return {
    visibleItems,
    isExpanded,
    canToggle,
    remainingCount,
    initialLimit,
    totalCount: items.length,
    toggleExpanded,
  };
}
