import "./ui.css";

function Skeleton({
  variant = "line",
  width,
  height,
  className = "",
  style,
  ...rest
}) {
  const inlineStyle = {
    ...(width !== undefined ? { width } : {}),
    ...(height !== undefined ? { height } : {}),
    ...style,
  };

  return (
    <span
      className={`hg-skeleton hg-skeleton--${variant} ${className}`.trim()}
      style={inlineStyle}
      aria-hidden="true"
      {...rest}
    />
  );
}

export function SkeletonGroup({ className = "", children, ...rest }) {
  return (
    <div
      className={`hg-skeleton-group ${className}`.trim()}
      aria-hidden="true"
      {...rest}
    >
      {children}
    </div>
  );
}

export default Skeleton;
