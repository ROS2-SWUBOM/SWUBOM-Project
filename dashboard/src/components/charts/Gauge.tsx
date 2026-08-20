import { useId } from "react";
import { arcPath } from "./util";

interface Props {
  value: number; // 0..1
  size: number;
  thick: number;
  showNum?: boolean;
}

/* 270° instrument gauge with tick marks, ported from the mockup */
export function Gauge({ value, size, thick, showNum = false }: Props) {
  const gid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const r = (size - thick) / 2 - 2;
  const cx = size / 2, cy = size / 2;
  const start = Math.PI * 0.75; // opens at the bottom: lower-left → top → lower-right
  const span = Math.PI * 1.5;

  const ticks = Array.from({ length: 11 }, (_, i) => {
    const a = start + (span * i) / 10;
    const r1 = r - thick / 2 - 3;
    const r2 = r - thick / 2 - 7;
    return {
      x1: cx + r1 * Math.cos(a), y1: cy + r1 * Math.sin(a),
      x2: cx + r2 * Math.cos(a), y2: cy + r2 * Math.sin(a),
    };
  });

  return (
    <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img" aria-label={`Score ${value}`}>
      <defs>
        <linearGradient id={gid} x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" stopColor="var(--accent)" />
          <stop offset="1" stopColor="var(--accent-2)" />
        </linearGradient>
      </defs>
      <path d={arcPath(cx, cy, r, start, start + span)} fill="none" stroke="var(--surface-3)" strokeWidth={thick} />
      {ticks.map((t, i) => (
        <line key={i} {...t} stroke="var(--axis)" strokeWidth={1} />
      ))}
      <path
        d={arcPath(cx, cy, r, start, start + span * Math.max(value, 0.001))}
        fill="none" stroke={`url(#${gid})`} strokeWidth={thick} strokeLinecap="butt"
        pathLength={1} className="draw-path"
      />
      {(() => {
        const a = start + span * value;
        const ex = cx + r * Math.cos(a), ey = cy + r * Math.sin(a);
        return (
          <>
            <circle cx={ex} cy={ey} r={thick * 0.42} fill="var(--accent-2)" className="pop-in" style={{ animationDelay: "1s" }} />
            <circle cx={ex} cy={ey} r={thick * 0.42} fill="none" stroke="var(--accent-2)" strokeWidth={1.5} className="gauge-end" />
          </>
        );
      })()}
      {showNum && (
        <text
          x={cx} y={cy + 1} textAnchor="middle" dominantBaseline="middle" fill="var(--ink)"
          style={{ fontSize: 15, fontWeight: 800, fontFamily: "var(--display)" }}
        >
          {value.toFixed(2)}
        </text>
      )}
    </svg>
  );
}
