import { useEffect, useId, useMemo, useRef, useState } from "react";
import "./ProbabilityTrendChart.css";

function defaultFormatDate(isoStr) {
  if (!isoStr) return "--";
  const parsed = new Date(isoStr);
  if (Number.isNaN(parsed.getTime())) return String(isoStr);
  return parsed.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * Shared longitudinal SVG trend chart for saved cardiovascular model probability outputs.
 * Supports desktop pointer hover, keyboard focus, and mobile tap-to-inspect tooltips.
 */
function ProbabilityTrendChart({
  points = [],
  title = "Recent Assessment Trend",
  subtitle,
  formatDate = defaultFormatDate,
  metricMode = "delta",
  patientFriendly = true,
  className = "",
  ariaLabel = "Assessment trend chart",
}) {
  const gradientId = useId().replace(/:/g, "");
  const stageRef = useRef(null);
  const [hoveredId, setHoveredId] = useState(null);
  const [pinnedId, setPinnedId] = useState(null);

  useEffect(() => {
    if (pinnedId === null) return undefined;
    const handleOutside = (e) => {
      if (stageRef.current && !stageRef.current.contains(e.target)) {
        setPinnedId(null);
      }
    };
    document.addEventListener("pointerdown", handleOutside);
    return () => document.removeEventListener("pointerdown", handleOutside);
  }, [pinnedId]);

  const chartData = useMemo(() => {
    if (!Array.isArray(points) || points.length < 2) return null;

    const width = 680;
    const height = 168;
    const padX = 20;
    const padY = 18;
    const plotW = width - padX * 2;
    const plotH = height - padY * 2;

    const coords = points.map((pt, idx) => {
      const clampedPct = Math.min(100, Math.max(0, Number(pt.pct ?? 0)));
      const x =
        points.length === 1
          ? padX + plotW / 2
          : padX + (idx / (points.length - 1)) * plotW;
      const y = padY + ((100 - clampedPct) / 100) * plotH;
      return {
        ...pt,
        pct: clampedPct,
        x,
        y,
        xPct: (x / width) * 100,
      };
    });

    const polylinePoints = coords
      .map((pt) => `${pt.x.toFixed(1)},${pt.y.toFixed(1)}`)
      .join(" ");
    const baselineY = padY + plotH;
    const areaPoints = `${coords[0].x.toFixed(1)},${baselineY.toFixed(1)} ${polylinePoints} ${coords[coords.length - 1].x.toFixed(1)},${baselineY.toFixed(1)}`;
    const thresholdY = padY + (50 / 100) * plotH;
    const values = coords.map((pt) => pt.pct);
    const earliestPct = coords[0].pct;
    const latestPct = coords[coords.length - 1].pct;

    return {
      width,
      height,
      padX,
      padY,
      baselineY,
      plotH,
      coords,
      polylinePoints,
      areaPoints,
      thresholdY,
      minPct: Math.min(...values),
      maxPct: Math.max(...values),
      latestPct,
      deltaPct: latestPct - earliestPct,
    };
  }, [points]);

  if (!chartData) return null;

  const selectedId = hoveredId ?? pinnedId;
  const inspectedPoint =
    selectedId !== null
      ? chartData.coords.find((pt) => pt.id === selectedId) || null
      : null;
  const pillPoint =
    inspectedPoint || chartData.coords[chartData.coords.length - 1];

  const handleTogglePin = (id) => {
    setPinnedId((prev) => (prev === id ? null : id));
  };

  return (
    <section
      className={`hg-trend-card ${className}`.trim()}
      aria-label={ariaLabel}
    >
      <div className="hg-trend-header">
        <div className="hg-trend-title-group">
          <h3>{title}</h3>
          {subtitle && <p>{subtitle}</p>}
        </div>

        <div className="hg-trend-metrics hg-tabular">
          {pillPoint && (
            <span className="hg-trend-active-pill">
              #{pillPoint.id}: <strong>{pillPoint.pct.toFixed(1)}%</strong>{" "}
              <span className="hg-trend-pill-date">
                ({formatDate(pillPoint.createdAt)})
              </span>
            </span>
          )}

          {metricMode === "range" ? (
            <>
              <span className="hg-trend-metric-chip">
                Range{" "}
                <strong>
                  {chartData.minPct.toFixed(1)}%–{chartData.maxPct.toFixed(1)}%
                </strong>
              </span>
              <span className="hg-trend-metric-chip">
                Latest <strong>{chartData.latestPct.toFixed(1)}%</strong>
              </span>
            </>
          ) : (
            <span className="hg-trend-metric-inline">
              Change{" "}
              <strong>
                {chartData.deltaPct >= 0 ? "+" : ""}
                {chartData.deltaPct.toFixed(1)} pp
              </strong>
            </span>
          )}
        </div>
      </div>

      <div ref={stageRef} className="hg-trend-stage">
        {inspectedPoint && (() => {
          const alignClass =
            inspectedPoint.xPct <= 30
              ? "is-align-left"
              : inspectedPoint.xPct >= 70
                ? "is-align-right"
                : "is-align-center";
          return (
            <div
              className={`hg-trend-tooltip ${alignClass} hg-tabular`}
              role="status"
              aria-live="polite"
              style={
                alignClass === "is-align-center"
                  ? { left: `${inspectedPoint.xPct}%` }
                  : undefined
              }
            >
              <span className="hg-trend-tooltip-title">
                #{inspectedPoint.id} · {inspectedPoint.pct.toFixed(1)}%
              </span>
              <span className="hg-trend-tooltip-meta">
                {patientFriendly
                  ? inspectedPoint.predictedClass === 1
                    ? "Higher Risk"
                    : "Lower Risk"
                  : inspectedPoint.predictedClass === 1
                    ? "Positive Signal"
                    : "Low Signal"}{" "}
                · {formatDate(inspectedPoint.createdAt)}
              </span>
            </div>
          );
        })()}

        <div className="hg-trend-frame">
          <div className="hg-trend-y-axis hg-tabular" aria-hidden="true">
            <span>100%</span>
            <span>50%</span>
            <span>0%</span>
          </div>

          <svg
            viewBox={`0 0 ${chartData.width} ${chartData.height}`}
            className="hg-trend-svg"
            role="img"
            aria-label={`Line chart of ${chartData.coords.length} saved model probabilities ranging from ${chartData.minPct.toFixed(1)}% to ${chartData.maxPct.toFixed(1)}%`}
          >
            <defs>
              <linearGradient
                id={`hgTrendFill-${gradientId}`}
                x1="0"
                y1="0"
                x2="0"
                y2="1"
              >
                <stop offset="0%" stopColor="currentColor" stopOpacity="0.24" />
                <stop offset="100%" stopColor="currentColor" stopOpacity="0.01" />
              </linearGradient>
            </defs>

            {[25, 75].map((pct) => {
              const y =
                chartData.padY + ((100 - pct) / 100) * chartData.plotH;
              return (
                <line
                  key={pct}
                  x1={chartData.padX}
                  y1={y}
                  x2={chartData.width - chartData.padX}
                  y2={y}
                  className="hg-trend-grid-line"
                />
              );
            })}

            <line
              x1={chartData.padX}
              y1={chartData.thresholdY}
              x2={chartData.width - chartData.padX}
              y2={chartData.thresholdY}
              className="hg-trend-threshold-line"
            />

            {inspectedPoint && (
              <line
                x1={inspectedPoint.x}
                y1={chartData.padY}
                x2={inspectedPoint.x}
                y2={chartData.baselineY}
                className="hg-trend-crosshair"
              />
            )}

            <polygon
              points={chartData.areaPoints}
              fill={`url(#hgTrendFill-${gradientId})`}
              className="hg-trend-area-fill"
            />

            <polyline
              fill="none"
              points={chartData.polylinePoints}
              className="hg-trend-line-path"
            />

            {chartData.coords.map((pt) => {
              const isSelected = inspectedPoint?.id === pt.id;
              return (
                <g
                  key={pt.id}
                  className={`hg-trend-node-group ${isSelected ? "is-active" : ""}`}
                  tabIndex={0}
                  role="button"
                  aria-label={`Assessment #${pt.id}, ${pt.pct.toFixed(1)} percent probability on ${formatDate(pt.createdAt)}`}
                  aria-pressed={pinnedId === pt.id}
                  onMouseEnter={() => setHoveredId(pt.id)}
                  onMouseLeave={() => setHoveredId(null)}
                  onFocus={() => setHoveredId(pt.id)}
                  onBlur={() => setHoveredId(null)}
                  onClick={() => handleTogglePin(pt.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      handleTogglePin(pt.id);
                    }
                  }}
                >
                  <circle cx={pt.x} cy={pt.y} r={14} fill="transparent" />
                  {isSelected && (
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={9}
                      className="hg-trend-node-halo"
                    />
                  )}
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={isSelected ? 7.5 : 5.5}
                    className={
                      pt.predictedClass === 1
                        ? "hg-trend-node hg-trend-node--elevated"
                        : "hg-trend-node hg-trend-node--reference"
                    }
                  >
                    <title>{`#${pt.id}: ${pt.pct.toFixed(2)}% (${formatDate(pt.createdAt)})`}</title>
                  </circle>
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      <div className="hg-trend-legend hg-tabular">
        <span>{patientFriendly ? "0% Lowest" : "0% baseline"}</span>
        <span>{patientFriendly ? "50% Reference Guide" : "50% dashed threshold"}</span>
        <span>{patientFriendly ? "100% Highest" : "100% ceiling"}</span>
      </div>
    </section>
  );
}

export default ProbabilityTrendChart;
