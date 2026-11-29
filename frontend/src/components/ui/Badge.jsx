import "./ui.css";

function Badge({
  variant = "neutral",
  size = "sm",
  dot = false,
  tabular = false,
  icon = null,
  className = "",
  children,
  ...rest
}) {
  const classes = [
    "hg-badge",
    `hg-badge--${variant}`,
    `hg-badge--${size}`,
    tabular ? "hg-tabular" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <span className={classes} {...rest}>
      {dot && <span className="hg-badge__dot" aria-hidden="true" />}
      {icon}
      {children}
    </span>
  );
}

export default Badge;
