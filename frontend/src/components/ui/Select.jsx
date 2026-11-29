import { useId } from "react";
import { ChevronDown } from "lucide-react";
import "./ui.css";

function Select({
  id,
  label,
  hint,
  error,
  options = null,
  placeholder,
  required = false,
  className = "",
  selectClassName = "",
  children,
  ...rest
}) {
  const generatedId = useId();
  const selectId = id || `hg-select-${generatedId}`;
  const hintId = hint ? `${selectId}-hint` : undefined;
  const errorId = error ? `${selectId}-error` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(" ") || undefined;

  const selectClasses = [
    "hg-select",
    error ? "hg-select--error" : "",
    selectClassName,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={`hg-field ${className}`.trim()}>
      {label && (
        <div className="hg-field__label-row">
          <label className="hg-field__label" htmlFor={selectId}>
            {label}
            {required && (
              <span className="hg-field__required" aria-hidden="true">
                *
              </span>
            )}
          </label>
        </div>
      )}

      <div className="hg-field__control">
        <select
          id={selectId}
          className={selectClasses}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...rest}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {Array.isArray(options)
            ? options.map((option) => (
                <option
                  key={option.value}
                  value={option.value}
                  disabled={option.disabled}
                >
                  {option.label}
                </option>
              ))
            : children}
        </select>
        <span className="hg-field__chevron" aria-hidden="true">
          <ChevronDown size={16} />
        </span>
      </div>

      {hint && !error && (
        <p id={hintId} className="hg-field__hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="hg-field__error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export default Select;
