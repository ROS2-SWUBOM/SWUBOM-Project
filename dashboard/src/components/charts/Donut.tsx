import { useState } from "react";
import { arcPath } from "./util";
import { ChartTip } from "./ChartTip";
import type { TipState } from "./ChartTip";

export interface DonutSegment {
  name: string;
  value: number;
  color: string;
}

interface Props {
  segments: DonutSegment[];
  total: number;
  size: number;
  subLabel: string;
}

export function Donut({ segments, total, size, subLabel }: Props) {
  const [tip, setTip] = useState<TipState | null>(null);
  const [hover, setHover] = useState<number | null>(null);

  const thick = Math.max(22, Math.round(size * 0.11));
  const r = (size - thick) / 2 - 10;
  const cx = size / 2, cy = size / 2;
  const sum = segments.reduce((a, s) => a + s.value, 0);
  const gap = 0.05;

  const outerTicks = Array.from({ length: 24 }, (_, i) => {
    const a = -Math.PI / 2 + (i * Math.PI) / 12;
    const r1 = r + thick / 2 + 3;
    const r2 = r + thick / 2 + (i % 6 === 0 ? 8 : 5);
    return {
      x1: cx + r1 * Math.cos(a), y1: cy + r1 * Math.sin(a),
      x2: cx + r2 * Math.cos(a), y2: cy + r2 * Math.sin(a),
    };
  });

  let angle = -Math.PI / 2;
  /* 합계 0 이면 호를 그리지 않는다 (0/0 → NaN 경로 방지) */
  const arcs = (sum > 0 ? segments.filter((s) => s.value > 0) : []).map((s) => {
    const span = (s.value / sum) * Math.PI * 2;
    const d = arcPath(cx, cy, r, angle + gap / 2, angle + span - gap / 2);
    angle += span;
    return { ...s, d };
  });

  return (
    <>
      <svg viewBox={`0 0 ${size} ${size}`} width="100%" role="img" aria-label="Severity distribution">
        {outerTicks.map((t, i) => (
          <line key={i} {...t} stroke="var(--axis)" strokeWidth={1} />
        ))}
        {sum === 0 && <circle cx={cx} cy={cy} r={r} fill="none" stroke="var(--border)" strokeWidth={thick} />}
        {arcs.map((s, i) => (
          <path
            key={s.name}
            d={s.d}
            fill="none"
            stroke={s.color}
            strokeWidth={hover === i ? thick + 4 : thick}
            pathLength={1}
            className="draw-path"
            style={{ cursor: "pointer", animationDelay: `${i * 110}ms`, transition: "stroke-width .15s" }}
            onMouseMove={(e) =>
              setTip({
                x: e.clientX,
                y: e.clientY,
                content: (
                  <>
                    <b>{s.name}</b>
                    <div className="row">
                      <span><i style={{ background: s.color }} />{s.value}</span>
                      <span>{Math.round((s.value / sum) * 100)}%</span>
                    </div>
                  </>
                ),
              })
            }
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => { setHover(null); setTip(null); }}
          />
        ))}
        <text x={cx} y={cy - 1} textAnchor="middle" fill="var(--ink)"
          style={{ fontSize: Math.round(size * 0.17), fontWeight: 800, letterSpacing: "-.03em", fontFamily: "var(--display)" }}>
          {total}
        </text>
        <text x={cx} y={cy + 21} textAnchor="middle" fill="var(--ink-3)" style={{ fontSize: 11 }}>
          {subLabel}
        </text>
      </svg>
      <ChartTip tip={tip} />
    </>
  );
}
