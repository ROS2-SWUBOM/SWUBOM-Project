import type { ReactNode } from "react";

export interface TipState {
  x: number;
  y: number;
  content: ReactNode;
}

/* Fixed-position tooltip shared by chart components.
   Clamping matches the mockup: keep inside the viewport, above the cursor. */
export function ChartTip({ tip }: { tip: TipState | null }) {
  if (!tip) return null;
  return (
    <div
      className="chart-tip"
      style={{
        display: "block",
        left: Math.min(tip.x + 14, window.innerWidth - 160),
        top: Math.max(10, tip.y - 70),
      }}
    >
      {tip.content}
    </div>
  );
}
