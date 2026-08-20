import { useState } from "react";
import { ChartTip } from "./ChartTip";
import type { TipState } from "./ChartTip";

export interface StackSeg {
  name: string;
  value: number;
  color: string;
}

interface Props {
  segments: StackSeg[];
  height?: number;
  label: string;
  showLegend?: boolean;
}

/* Single horizontal stacked bar with in-bar counts and animated grow-in. */
export function StackedBar({ segments, height = 52, label, showLegend = true }: Props) {
  const [tip, setTip] = useState<TipState | null>(null);
  const total = segments.reduce((a, s) => a + s.value, 0) || 1;
  return (
    <div className="stackbar-wrap">
      <div className="stackbar" style={{ height }} role="img" aria-label={`${label}: ${segments.map((s) => `${s.name} ${s.value}`).join(", ")}`}>
        {segments.map((s, i) => {
          const pct = (s.value / total) * 100;
          return (
            <i
              key={s.name}
              className="grow-x"
              style={{ width: `${pct}%`, background: s.color, animationDelay: `${i * 90}ms` }}
              onMouseMove={(e) =>
                setTip({
                  x: e.clientX, y: e.clientY,
                  content: (
                    <>
                      <b>{s.name}</b>
                      <div className="row"><span>{s.value}</span><span>{Math.round(pct)}%</span></div>
                    </>
                  ),
                })
              }
              onMouseLeave={() => setTip(null)}
            >
              {pct > 9 && <span>{s.name} <b>{s.value}</b></span>}
            </i>
          );
        })}
      </div>
      {showLegend && (
        <div className="legend">
          {segments.map((s) => (
            <span key={s.name}><i style={{ background: s.color }} />{s.name} · {s.value}</span>
          ))}
        </div>
      )}
      <ChartTip tip={tip} />
    </div>
  );
}
