import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import type { ReactNode } from "react";

interface Props {
  open: boolean;
  title: ReactNode;
  onClose: () => void;
  children: ReactNode;
  width?: number;
  eyebrow?: ReactNode;
}

/* Generic right-hand drill-down panel (L1 layer).
   Esc / scrim click closes; focus moves into the panel on open. */
export function Drawer({ open, title, onClose, children, width = 420, eyebrow }: Props) {
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    addEventListener("keydown", onKey);
    ref.current?.focus();
    return () => removeEventListener("keydown", onKey);
  }, [open, onClose]);

  /* Portal to <body>: animated ancestors (transform) would otherwise become the
     containing block of the fixed panel and trap it inside the hero. */
  return createPortal(
    <>
      <div className={"scrim" + (open ? " on" : "")} onClick={onClose} />
      <div className="drawer-host">
      <aside
        ref={ref}
        tabIndex={-1}
        className={"slideover drawer" + (open ? " open" : "")}
        style={{ width }}
        aria-hidden={!open}
        aria-label={typeof title === "string" ? title : "Details"}
      >
        {open && (
          <>
            <div className="slideover-head">
              <div style={{ minWidth: 0 }}>
                {eyebrow && <div className="drawer-eyebrow">{eyebrow}</div>}
                <h3>{title}</h3>
              </div>
              <button className="icon-btn" style={{ marginLeft: "auto" }} onClick={onClose} aria-label="Close panel">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
                  <path d="M18 6L6 18M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="slideover-body">{children}</div>
          </>
        )}
      </aside>
      </div>
    </>,
    document.body,
  );
}
