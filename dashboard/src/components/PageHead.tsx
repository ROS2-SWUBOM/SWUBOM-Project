import type { ReactNode } from "react";

interface Props {
  code: string;
  title: ReactNode;
  sub?: ReactNode;
  actions?: ReactNode;
}

export function PageHead({ code, title, sub, actions }: Props) {
  return (
    <div className="page-head">
      <div>
        <span className="h-code">{code}</span>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      <div className="spacer" />
      {actions}
    </div>
  );
}
