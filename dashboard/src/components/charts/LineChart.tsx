import { useId, useRef, useState } from "react";
import { smoothPath } from "./util";
import { ChartTip } from "./ChartTip";
import type { TipState } from "./ChartTip";

export interface LineSeries {
  name: string;
  data: number[];
  color: string;
  area?: boolean;
}

interface Props {
  series: LineSeries[];
  labels: string[];
  label?: string;
  max?: number;
  ticks?: number;
  xEvery?: number;
  fmt?: (v: number) => string;
  height?: number; // viewBox height (default 308)
}

export function LineChart({ series, labels, label, max, ticks = 4, xEvery = 2, fmt, height = 308 }: Props) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const svgRef = useRef<SVGSVGElement>(null);
  const [tip, setTip] = useState<TipState | null>(null);
  const [crossX, setCrossX] = useState<number | null>(null);

  const W = 720, H = height, padL = 44, padR = 18, padT = 18, padB = 32;
  const maxV = max ?? Math.max(...series.flatMap((s) => s.data)) * 1.15;
  // 라벨 1개(첫 스캔 이력)일 때 0으로 나누기 방지 — 중앙 단일점으로 렌더
  const X = (i: number) =>
    labels.length < 2
      ? padL + (W - padL - padR) / 2
      : padL + (i * (W - padL - padR)) / (labels.length - 1);
  const Y = (v: number) => H - padB - (v / maxV) * (H - padT - padB);
  const format = (v: number) => (fmt ? fmt(v) : String(Math.round(v)));

  const onMove = (e: React.MouseEvent) => {
    const svg = svgRef.current;
    if (!svg) return;
    const r = svg.getBoundingClientRect();
    const fx = ((e.clientX - r.left) / r.width) * W;
    let i = Math.round((fx - padL) / ((W - padL - padR) / (labels.length - 1)));
    i = Math.max(0, Math.min(labels.length - 1, i));
    setCrossX(X(i));
    setTip({
      x: e.clientX,
      y: e.clientY,
      content: (
        <>
          <b>{labels[i]}</b>
          {series.map((s) => (
            <div className="row" key={s.name}>
              <span><i style={{ background: s.color }} />{s.name}</span>
              <b>{format(s.data[i])}</b>
            </div>
          ))}
        </>
      ),
    });
  };

  return (
    <>
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={label || "Trend chart"}>
        <defs>
          {series.map((s, i) =>
            s.area ? (
              <linearGradient key={i} id={`ar${uid}${i}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor={s.color} stopOpacity=".30" />
                <stop offset="1" stopColor={s.color} stopOpacity="0" />
              </linearGradient>
            ) : null,
          )}
        </defs>
        {Array.from({ length: ticks + 1 }, (_, i) => {
          const v = (maxV / ticks) * i;
          const y = Y(v);
          return (
            <g key={i}>
              <line x1={padL} x2={W - padR} y1={y} y2={y} stroke="var(--grid)" strokeWidth={1} />
              <text x={padL - 7} y={y + 3} textAnchor="end" className="axis-t">{format(v)}</text>
            </g>
          );
        })}
        {labels.map((lb, i) =>
          i % xEvery ? null : (
            <text key={lb} x={X(i)} y={H - 8} textAnchor="middle" className="axis-t">{lb}</text>
          ),
        )}
        {series.map((s, si) => {
          const pts = s.data.map((v, i) => [X(i), Y(v)] as [number, number]);
          const line = smoothPath(pts);
          const li = s.data.length - 1;
          return (
            <g key={s.name}>
              {s.area && (
                <path className="fade-in" style={{ animationDelay: ".6s" }} d={`${line} L${X(li).toFixed(1)},${H - padB} L${X(0).toFixed(1)},${H - padB} Z`} fill={`url(#ar${uid}${si})`} />
              )}
              <path d={line} fill="none" stroke={s.color} strokeWidth={si === 0 ? 3 : 2.2} strokeLinejoin="round" strokeLinecap="round"
                pathLength={1} className="draw-line" style={{ animationDelay: `${si * 150}ms` }} />
              <circle cx={X(li)} cy={Y(s.data[li])} r={si === 0 ? 6 : 4.5} fill={s.color} stroke="var(--surface)" strokeWidth={2.5}
                className="pop-in" style={{ animationDelay: `${900 + si * 150}ms` }} />
              {si === 0 && <circle cx={X(li)} cy={Y(s.data[li])} r={6} fill="none" stroke={s.color} className="ring-pulse" />}
              {si === 0 && (
                <text x={X(li) - 10} y={Y(s.data[li]) - 13} textAnchor="end" fill="var(--ink)"
                  style={{ fontSize: 15, fontWeight: 800, fontFamily: "var(--display)" }}>
                  {format(s.data[li])}
                </text>
              )}
            </g>
          );
        })}
        {crossX != null && (
          <line x1={crossX} x2={crossX} y1={padT} y2={H - padB} stroke="var(--axis)" strokeWidth={1} />
        )}
        <rect
          x={padL} y={padT} width={W - padL - padR} height={H - padT - padB} fill="transparent"
          onMouseMove={onMove}
          onMouseLeave={() => { setCrossX(null); setTip(null); }}
        />
      </svg>
      <ChartTip tip={tip} />
    </>
  );
}
