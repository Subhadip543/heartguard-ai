/**
 * Subtle water-drop radial ripple interaction for clickable cards & navigation surfaces.
 * Originates from pointer coordinates or center on keyboard activation,
 * respects reduced motion, and cleans itself up without blocking clicks/links.
 */
export function isMotionReduced() {
  if (typeof window === "undefined") return true;
  return Boolean(
    window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ||
      document.documentElement?.dataset?.hcReducedMotion === "true"
  );
}

export function triggerWaterDropRipple(event, targetOverride = null) {
  if (isMotionReduced()) return;

  const target = targetOverride || event?.currentTarget;
  if (!target || typeof target.getBoundingClientRect !== "function") return;

  const rect = target.getBoundingClientRect();
  if (!rect.width || !rect.height) return;

  const hasPointerCoords =
    typeof event?.clientX === "number" &&
    typeof event?.clientY === "number" &&
    (event.clientX !== 0 || event.clientY !== 0);

  const localX = hasPointerCoords ? event.clientX - rect.left : rect.width / 2;
  const localY = hasPointerCoords ? event.clientY - rect.top : rect.height / 2;
  const diameter = Math.max(rect.width, rect.height) * 2.15;

  const wave = document.createElement("span");
  wave.className = "hg-ripple-wave";
  wave.style.width = `${Math.ceil(diameter)}px`;
  wave.style.height = `${Math.ceil(diameter)}px`;
  wave.style.left = `${Math.round(localX)}px`;
  wave.style.top = `${Math.round(localY)}px`;

  if (!target.classList.contains("hg-ripple-surface")) {
    target.classList.add("hg-ripple-surface");
  }

  target.appendChild(wave);

  const cleanup = () => {
    wave.remove();
  };
  wave.addEventListener("animationend", cleanup, { once: true });
  setTimeout(cleanup, 620);
}

export function getRippleProps() {
  return {
    onPointerDown: (e) => triggerWaterDropRipple(e),
    onKeyDown: (e) => {
      if (e.key === "Enter" || e.key === " ") {
        triggerWaterDropRipple(e);
      }
    },
  };
}
