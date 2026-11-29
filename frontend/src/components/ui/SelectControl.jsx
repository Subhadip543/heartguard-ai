import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown } from "lucide-react";
import "./SelectControl.css";

/**
 * Accessible, theme-aware anchored listbox dropdown preventing native OS/DevTools
 * select popup detachment while maintaining keyboard, touch, and label support.
 */
function SelectControl({
  id,
  name,
  value = "",
  onChange,
  options = [],
  placeholder = "Select an option",
  invalid = false,
  disabled = false,
  required = false,
  className = "",
  ariaLabel,
  ariaDescribedBy,
}) {
  const generatedId = useId();
  const controlId = id || `hg-select-ctrl-${generatedId}`;
  const listboxId = `${controlId}-listbox`;

  const triggerRef = useRef(null);
  const menuRef = useRef(null);

  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [menuStyle, setMenuStyle] = useState(null);

  const selectedOption = options.find((opt) => String(opt.value) === String(value)) || null;

  const computePosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;
    const rect = trigger.getBoundingClientRect();
    const vw = window.innerWidth || document.documentElement.clientWidth;
    const vh = window.innerHeight || document.documentElement.clientHeight;
    const isMobileShell = vw <= 767;
    const topSafe = isMobileShell ? 62 : 12;
    const bottomSafe = isMobileShell ? vh - 72 : vh - 12;

    const spaceBelow = Math.max(0, bottomSafe - rect.bottom - 6);
    const spaceAbove = Math.max(0, rect.top - topSafe - 6);
    const openUpward = spaceBelow < 180 && spaceAbove > spaceBelow;
    const rawMaxHeight = Math.min(240, Math.max(84, openUpward ? spaceAbove : spaceBelow));
    const minBottomOffset = vh - bottomSafe;
    const clampedBottom = Math.max(
      minBottomOffset,
      Math.min(Math.round(vh - rect.top + 6), vh - topSafe - rawMaxHeight)
    );
    const clampedTop = Math.max(
      topSafe,
      Math.min(Math.round(rect.bottom + 6), bottomSafe - rawMaxHeight)
    );

    const left = Math.max(8, Math.min(rect.left, vw - rect.width - 8));
    setMenuStyle({
      left: `${Math.round(left)}px`,
      width: `${Math.round(rect.width)}px`,
      maxHeight: `${Math.round(rawMaxHeight)}px`,
      ...(openUpward
        ? { bottom: `${clampedBottom}px`, top: "auto" }
        : { top: `${clampedTop}px`, bottom: "auto" }),
    });
  }, []);

  useLayoutEffect(() => {
    if (!isOpen) return;
    computePosition();
  }, [isOpen, computePosition]);

  useEffect(() => {
    if (!isOpen) return undefined;

    const handleReposition = () => computePosition();
    const handleOutside = (e) => {
      if (
        triggerRef.current?.contains(e.target) ||
        menuRef.current?.contains(e.target)
      ) {
        return;
      }
      setIsOpen(false);
    };

    window.addEventListener("resize", handleReposition);
    window.addEventListener("scroll", handleReposition, true);
    document.addEventListener("pointerdown", handleOutside);

    return () => {
      window.removeEventListener("resize", handleReposition);
      window.removeEventListener("scroll", handleReposition, true);
      document.removeEventListener("pointerdown", handleOutside);
    };
  }, [isOpen, computePosition]);

  const openMenu = () => {
    if (disabled) return;
    const currentIdx = options.findIndex((o) => String(o.value) === String(value));
    setActiveIndex(currentIdx >= 0 ? currentIdx : 0);
    computePosition();
    setIsOpen(true);
  };

  const commitValue = (nextValue) => {
    setIsOpen(false);
    if (typeof onChange === "function") {
      onChange({
        target: {
          name: name || "",
          value: String(nextValue),
        },
      });
    }
    triggerRef.current?.focus();
  };

  const handleKeyDown = (e) => {
    if (disabled) return;

    if (!isOpen) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openMenu();
      }
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % Math.max(1, options.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) =>
        prev <= 0 ? Math.max(0, options.length - 1) : prev - 1
      );
    } else if (e.key === "Home") {
      e.preventDefault();
      setActiveIndex(0);
    } else if (e.key === "End") {
      e.preventDefault();
      setActiveIndex(Math.max(0, options.length - 1));
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (activeIndex >= 0 && options[activeIndex]) {
        commitValue(options[activeIndex].value);
      }
    } else if (e.key === "Escape") {
      e.preventDefault();
      setIsOpen(false);
      triggerRef.current?.focus();
    } else if (e.key === "Tab") {
      setIsOpen(false);
    }
  };

  const menuPortal =
    isOpen && menuStyle
      ? createPortal(
          <div
            ref={menuRef}
            id={listboxId}
            role="listbox"
            className="hg-select-popover"
            style={menuStyle}
            aria-label={ariaLabel || placeholder}
          >
            {options.map((opt, idx) => {
              const isSelected = String(opt.value) === String(value);
              const isHighlighted = idx === activeIndex;
              return (
                <button
                  key={String(opt.value)}
                  type="button"
                  role="option"
                  id={`${controlId}-opt-${idx}`}
                  aria-selected={isSelected}
                  disabled={Boolean(opt.disabled)}
                  data-value={String(opt.value)}
                  className={`hg-select-option ${isSelected ? "is-selected" : ""} ${
                    isHighlighted ? "is-highlighted" : ""
                  } ${opt.disabled ? "is-disabled" : ""}`}
                  onMouseEnter={() => {
                    if (!opt.disabled) setActiveIndex(idx);
                  }}
                  onClick={() => {
                    if (!opt.disabled) commitValue(opt.value);
                  }}
                >
                  <span>{opt.label}</span>
                  {isSelected && <Check size={15} aria-hidden="true" />}
                </button>
              );
            })}
          </div>,
          document.body
        )
      : null;

  return (
    <div className={`hg-select-control ${className}`.trim()}>
      <button
        ref={triggerRef}
        id={controlId}
        name={name}
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-controls={isOpen ? listboxId : undefined}
        aria-activedescendant={
          isOpen && activeIndex >= 0 ? `${controlId}-opt-${activeIndex}` : undefined
        }
        aria-invalid={invalid || undefined}
        aria-required={required || undefined}
        aria-label={ariaLabel}
        aria-describedby={ariaDescribedBy}
        disabled={disabled}
        data-value={String(value)}
        className={`hg-select-trigger ${!selectedOption ? "is-placeholder" : ""} ${
          invalid ? "is-invalid" : ""
        } ${isOpen ? "is-open" : ""}`}
        onClick={() => (isOpen ? setIsOpen(false) : openMenu())}
        onKeyDown={handleKeyDown}
      >
        <span className="hg-select-value">
          {selectedOption ? selectedOption.label : placeholder}
        </span>
        <ChevronDown
          size={16}
          className={`hg-select-chevron ${isOpen ? "is-rotated" : ""}`}
          aria-hidden="true"
        />
      </button>
      {menuPortal}
    </div>
  );
}

export default SelectControl;
