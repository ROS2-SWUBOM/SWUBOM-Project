import { useState } from "react";
import { ChartTip } from "./ChartTip";
import type { TipState } from "./ChartTip";

export interface HBarRow {
  key: string;
  label: string;
  color: string;
  /* one or two segments (e.g. CVE | Behavior). Values are absolute counts. */
  parts: { name: string; value: number; tone?: "solid" | "hatch" }[];
}

interface Props {
  rows: HBarRow[];
  max?: number;
  height?: number; // bar thickness
  valueFmt?: (v: number) => string;
}

/* Horizontal grouped bars with animated grow-in; two-tone support via hatch pattern. */
export function HBars({ rows, max, height = 22, valueFmt }: Props) {
  const [tip, setTip] = useState<TipState | null>(null);
  const totals = rows.map((r) => r.parts.reduce((a, p) => a + p.value, 0));
  const mx = max ?? Math.max(1, ...totals);
  const fmt = valueFmt ?? ((v: number) => String(v));

  return (
    <div className="hbars" style={{ "--hb-h": `${height}px` } as React.CSSProperties}>
      {rows.map((r, i) => {
        const total = totals[i];
        return (
          <div
            className="hbar"
            key={r.key}
            style={{ "--i": i } as React.CSSProperties}
            onMouseMove={(e) =>
              setTip({
                x: e.clientX, y: e.clientY,
                content: (
                  <>
                    <b>{r.label}</b>
                    {r.parts.map((p) => (
                      <div className="row" key={p.name}>
                        <span><i style={{ background: r.color, opacity: p.tone === "hatch" ? 0.5 : 1 }} />{p.name}</span>
                        <b>{fmt(p.value)}</b>
                      </div>
                    ))}
                  </>
                ),
              })
            }
            onMouseLeave={() => setTip(null)}
          >
            <span className="hbar-lab">
              <i style={{ background: r.color }} />
              {r.label}
            </span>
            <span className="hbar-track">
              {r.parts.map((p, pi) => (
                <i
                  key={p.name}
                  className={"hbar-seg grow-x" + (p.tone === "hatch" ? " hatch" : "")}
                  style={{
                    width: `${(p.value / mx) * 100}%`,
                    background: r.color,
                    animationDelay: `${i * 70 + pi * 120}ms`,
                  }}
                />
              ))}
            </span>
            <b className="hbar-val">{fmt(total)}</b>
          </div>
        );
      })}
      <ChartTip tip={tip} />
    </div>
  );
}
