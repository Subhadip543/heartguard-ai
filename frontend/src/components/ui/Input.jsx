import { useId } from "react";
import "./ui.css";

function Input({
  id,
  label,
  hint,
  error,
  unit,
  prefixIcon = null,
  tabular = false,
  required = false,
  className = "",
  inputClassName = "",
  ...rest
}) {
  const generatedId = useId();
  const inputId = id || `hg-input-${generatedId}`;
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errorId = error ? `${inputId}-error` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(" ") || undefined;

  const inputClasses = [
    "hg-input",
    prefixIcon ? "hg-input--with-prefix" : "",
    unit ? "hg-input--with-unit" : "",
    error ? "hg-input--error" : "",
    tabular ? "hg-tabular" : "",
    inputClassName,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={`hg-field ${className}`.trim()}>
      {label && (
        <div className="hg-field__label-row">
          <label className="hg-field__label" htmlFor={inputId}>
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
        {prefixIcon && (
          <span className="hg-field__icon" aria-hidden="true">
            {prefixIcon}
          </span>
        )}
        <input
          id={inputId}
          className={inputClasses}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...rest}
        />
        {unit && (
          <span className="hg-field__unit" aria-hidden="true">
            {unit}
          </span>
        )}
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

export default Input;
