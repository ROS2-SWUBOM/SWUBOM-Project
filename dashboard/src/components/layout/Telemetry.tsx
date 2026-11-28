import { useEffect, useRef, useState } from "react";
import { useWsApi } from "../../api/WorkspaceContext";
import { formatKst } from "../../utils/time";
import { getSummary } from "../../api/client";
import { useI18n } from "../../i18n/I18nContext";

/* Telemetry marquee: one continuous band that scrolls left like an LED board.
   Every value comes from the current scan (summary.json ← scripts/export_dashboard.py);
   nothing here is hard-coded. The band is duplicated once so the loop is seamless. */
export function Telemetry() {
  const { data } = useWsApi(getSummary);
  const { lang } = useI18n();
  const trackRef = useRef<HTMLDivElement>(null);
  const [duration, setDuration] = useState(40);

  useEffect(() => {
    const el = trackRef.current;
    if (!el) return;
    /* speed ≈ 70 px/s regardless of content length */
    const half = el.scrollWidth / 2;
    setDuration(Math.max(20, half / 70));
  }, [data, lang]);

  if (!data) return <div className="telemetry" aria-label="System telemetry" />;

  const { scan, kpi, trust, reachability: r } = data;
  const scannedAt = formatKst(scan.scannedAt);
  const delta = `${trust.delta >= 0 ? "+" : ""}${trust.delta.toFixed(2)}`;
  const ko = lang === "ko";

  const items: React.ReactNode[] = [
    <>ROS 2 <b>{scan.rosDistro}</b> · {scan.os}</>,
    <>WS <b>{scan.workspacePath}</b></>,
    <>{ko ? "패키지" : "PKGS"} <b>{kpi.packages}</b> · {ko ? "구성요소" : "COMPONENTS"} <b>{kpi.components}</b></>,
    <>SCAN <b>#{scan.scanId}</b> · {scannedAt} KST</>,
    <>{ko ? "그래프" : "GRAPH"} <b>{scan.graphNodes}N / {scan.graphEdges}E</b></>,
    <>{ko ? "증거 커버리지" : "EVIDENCE COV"} <b className="tup">{(scan.evidenceCoverage * 100).toFixed(1)}%</b></>,
    <>{ko ? "미해결 진단" : "OPEN FINDINGS"} <b>{kpi.openFindings}</b> · CRITICAL <b className="tdown">{kpi.criticalFindings}</b></>,
    <>{ko ? "도달성" : "REACHABILITY"} · {ko ? "도달" : "REACHABLE"} <b className="tdown">{r.reachable}</b> / {ko ? "격리" : "ISOLATED"} <b className="tup">{r.verifiedNotReachable}</b> / {ko ? "증거부족" : "MISSING"} <b>{r.evidenceMissing}</b></>,
    trust.status === "pending"
      ? <>SCTS <b>{ko ? "미산출" : "NOT COMPUTED"}</b></>
      : <>SCTS <b className="tup">{trust.scts.toFixed(2)}</b> · {ko ? "직전 대비" : "VS PREV"} <b className="tup">{delta}</b></>,
  ];

  const band = (key: string, hidden = false) => (
    <div className="tele-band" key={key} aria-hidden={hidden}>
      {items.map((it, i) => <span key={i}>{it}</span>)}
    </div>
  );

  return (
    <div className="telemetry marquee" aria-label="System telemetry" role="marquee">
      <div className="tele-track" ref={trackRef} style={{ "--tele-dur": `${duration}s` } as React.CSSProperties}>
        {band("a")}
        {band("b", true)}
      </div>
    </div>
  );
}
