import type { ReactNode } from "react";

interface Props {
  onClick: () => void;
  children: ReactNode;
  className?: string;
  label?: string;
  hint?: string;
  style?: React.CSSProperties;
}

/* Clickable block with a consistent "▸ 자세히" affordance and keyboard support. */
export function Tap({ onClick, children, className, label, hint, style }: Props) {
  return (
    <div
      className={"tap" + (className ? ` ${className}` : "")}
      role="button"
      tabIndex={0}
      aria-label={label}
      style={style}
      onClick={onClick}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onClick(); } }}
    >
      {children}
      {hint && <span className="tap-hint">▸ {hint}</span>}
    </div>
  );
}
