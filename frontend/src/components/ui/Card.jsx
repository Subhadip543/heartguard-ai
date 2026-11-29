import "./ui.css";

function Card({
  as: Component = "div",
  variant = "default",
  padding = "md",
  className = "",
  children,
  ...rest
}) {
  const classes = [
    "hg-card",
    `hg-card--${variant}`,
    `hg-card--pad-${padding}`,
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <Component className={classes} {...rest}>
      {children}
    </Component>
  );
}

export function CardHeader({ className = "", children, ...rest }) {
  return (
    <div className={`hg-card__header ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export function CardTitle({ as: Heading = "h3", className = "", children, ...rest }) {
  return (
    <Heading className={`hg-card__title ${className}`.trim()} {...rest}>
      {children}
    </Heading>
  );
}

export function CardDescription({ className = "", children, ...rest }) {
  return (
    <p className={`hg-card__description ${className}`.trim()} {...rest}>
      {children}
    </p>
  );
}

export function CardContent({ className = "", children, ...rest }) {
  return (
    <div className={`hg-card__content ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export function CardFooter({ className = "", children, ...rest }) {
  return (
    <div className={`hg-card__footer ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export default Card;
