import { smoothPath } from "./util";

interface Props {
  data: number[];
  color?: string;
}

export function Sparkline({ data, color = "var(--accent)" }: Props) {
  const W = 94, H = 36;
  const mn = Math.min(...data);
  const mx = Math.max(...data);
  const rg = mx - mn || 1;
  // 데이터 1점(첫 스캔 이력)일 때 0으로 나누기 방지 — 중앙 단일점으로 렌더
  const X = (i: number) =>
    data.length < 2 ? W / 2 : 2 + (i * (W - 8)) / (data.length - 1);
  const Y = (v: number) => H - 5 - ((v - mn) / rg) * (H - 10);
  const pts = data.map((v, i) => [X(i), Y(v)] as [number, number]);
  const line = smoothPath(pts);
  const last = data.length - 1;

  return (
    <span className="kpi-spark">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} aria-hidden="true">
        <path className="spark-area" d={`${line} L${X(last).toFixed(1)},${H - 2} L2,${H - 2} Z`} fill={color} opacity=".13" />
        <path className="spark-line" pathLength={1} d={line} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
        <circle className="spark-dot" cx={X(last)} cy={Y(data[last])} r={3} fill={color} />
      </svg>
    </span>
  );
}
