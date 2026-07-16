import { useApi } from "../../api/useApi";
import { getSummary } from "../../api/client";

export function Telemetry() {
  const { data } = useApi(getSummary);
  if (!data) return <div className="telemetry" aria-label="System telemetry" />;

  const { scan, kpi, trust } = data;
  const scannedAt = scan.scannedAt.replace("T", " ").slice(0, 19);

  return (
    <div className="telemetry" aria-label="System telemetry">
      <span>ROS 2 <b>{scan.rosDistro}</b> · {scan.os}</span>
      <span>WS <b>{scan.workspacePath}</b> · PKGS <b>{kpi.packages}</b></span>
      <span>SCAN <b>#{scan.scanId}</b> · {scannedAt} KST</span>
      <span>GRAPH <b>{scan.graphNodes}N / {scan.graphEdges}E</b></span>
      <span>EVIDENCE COV <b className="tup">{(scan.evidenceCoverage * 100).toFixed(1)}%</b></span>
      <span>SCTS <b className="tup">{trust.scts.toFixed(2)}</b> <b className="tup">▲{trust.delta.toFixed(2)}</b></span>
    </div>
  );
}
