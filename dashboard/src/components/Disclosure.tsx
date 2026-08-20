import { useState } from "react";
import type { ReactNode } from "react";

interface Props {
  label: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}

/* Inline expand/collapse — used to demote tables and formulas below the hero. */
export function Disclosure({ label, children, defaultOpen = false, className }: Props) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className={"disclosure" + (open ? " open" : "") + (className ? ` ${className}` : "")}>
      <button className="disclosure-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="disclosure-chev" aria-hidden="true">▸</span>
        <span>{label}</span>
      </button>
      {open && <div className="disclosure-body">{children}</div>}
    </div>
  );
}
