import { Loader2 } from "lucide-react";
import "./ui.css";

function Button({
  as: Component = "button",
  variant = "primary",
  size = "md",
  type,
  loading = false,
  disabled = false,
  fullWidth = false,
  leftIcon = null,
  rightIcon = null,
  className = "",
  children,
  ...rest
}) {
  const isNativeButton = Component === "button";
  const isDisabled = Boolean(disabled || loading);

  const classes = [
    "hg-btn",
    `hg-btn--${variant}`,
    `hg-btn--${size}`,
    fullWidth ? "hg-btn--full" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <Component
      className={classes}
      type={isNativeButton ? type || "button" : undefined}
      disabled={isNativeButton ? isDisabled : undefined}
      aria-disabled={!isNativeButton && isDisabled ? true : undefined}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? (
        <Loader2 size={16} className="hg-btn__spinner" aria-hidden="true" />
      ) : (
        leftIcon
      )}
      {children}
      {!loading && rightIcon}
    </Component>
  );
}

export default Button;
