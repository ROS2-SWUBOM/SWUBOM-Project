/* Data contract between the ros2_sbom pipeline and the dashboard.
   Served as static JSON during development (/data/*.json);
   the same shapes will later be served by a FastAPI backend. */

export type Ecosystem = "ros" | "apt" | "pip" | "unknown";
export type Severity = "critical" | "high" | "medium" | "low";

export interface ScanMeta {
  scanId: number;
  workspace: string;
  workspacePath: string;
  rosDistro: string;
  os: string;
  scannedAt: string;
  graphNodes: number;
  graphEdges: number;
  evidenceCoverage: number; // 0..1
}

export interface Kpi {
  packages: number;
  packagesSpark: number[];
  components: number;
  componentsSpark: number[];
  openFindings: number;
  criticalFindings: number;
  findingsSpark: number[];
}

export interface TrustScores {
  scts: number;
  behavior: number;
  impact: number;
  behaviorWeight: number;
  impactWeight: number;
  delta: number; // vs previous scan
}

export interface SeverityCounts {
  critical: number;
  high: number;
  medium: number;
  low: number;
}

export interface AffectedPackage {
  name: string;
  findings: number;
}

export interface EcosystemCounts {
  ros: number;
  apt: number;
  pip: number;
  unknown: number;
}

export interface RuntimeSurface {
  executables: number;
  libraries: number;
  launchFiles: number;
  pluginLibs: number;
  msgInterfaces: number;
}

export interface Reachability {
  reachable: number;
  verifiedNotReachable: number;
  evidenceMissing: number;
  interfaces: string[];
}

export interface TrendSeries {
  labels: string[];
  openFindings: number[];
  criticalFindings: number[];
  scts: number[];
  behavior: number[];
  impact: number[];
}

export interface Summary {
  scan: ScanMeta;
  kpi: Kpi;
  trust: TrustScores;
  severity: SeverityCounts;
  topAffected: AffectedPackage[];
  ecosystems: EcosystemCounts;
  runtimeSurface: RuntimeSurface;
  reachability: Reachability;
  trend: TrendSeries;
  sctsEvidence: { behavior: EvidenceMetric[]; impact: EvidenceMetric[] };
  actions?: ActionItem[];
}

export interface LocalizedText {
  en: string;
  ko: string;
}

export type SeverityKey = "crit" | "high" | "med" | "low";
export type BadgeCls = "crit" | "high" | "med" | "low" | "ok";

export interface Finding {
  severity: SeverityKey;
  id: string;
  pkg: string;
  confidence: number;
  status: { cls: BadgeCls; label: LocalizedText };
  file: LocalizedText;
  title: LocalizedText;
  desc: LocalizedText;
  /* CVE findings only */
  cve?: string;
  cvss?: string;
  fix?: LocalizedText;
}

export interface FindingsData {
  cve: Finding[];
  config: Finding[];
  triage: { verifiedNotReachable: number; reachable: number; needsEvidence: number };
}

export type GraphNodeType = "comp" | "exe" | "node" | "topic" | "crit";

export interface GraphNode {
  id: string;
  x: number;
  y: number;
  type: GraphNodeType;
  label: string;
  sub?: string;
  vuln?: boolean;
}

export interface GraphEdge {
  from: string;
  to: string;
  paths: number[];
}

export interface ImpactPath {
  k: number;
  confidence: number;
  verdict: { cls: BadgeCls; label: LocalizedText };
  route: string;
  steps: { en: [string, string][]; ko: [string, string][] };
}

export interface ImpactData {
  stats: { nodes: number; edges: number; coverage: number; candidatePaths: number; target: string };
  focus: { pkg: string; cve: string };
  graph: {
    layers: { label: string; x: number }[];
    nodes: GraphNode[];
    edges: GraphEdge[];
  };
  paths: ImpactPath[];
}

export interface EvidenceMetric {
  labelKey: string; // i18n dict key (bm1..bm4, im1..im3)
  value: string;
  weight: number;
  contrib: string;
  negative?: boolean;
}

export interface SbomPackage {
  name: string;
  version: string;
  ecosystem: Ecosystem;
  purl: string;
  license: string;
  /* verified: baseline 해시 일치 · unsigned: 해시 미검증 · missing: baseline 없음 · tampered: baseline 과 해시 불일치 */
  integrity: "verified" | "unsigned" | "missing" | "tampered";
  vulnerable?: boolean;
  links: string[];
}

/* 국정원 NIS-SBOM 적합성 실측 리포트 — output/nis_compliance_report.json
   (생성: scripts/run_stage3.py 또는 scripts/run_nis_compliance.py) */
export type NisStatus = "ok" | "part" | "miss" | "na";

export interface NisReportItem {
  n: number;
  field: string;
  field_ko: string;
  status: NisStatus;
  coverage_pct: number;
  detail: string;
}

export interface NisReport {
  standard: string;
  generated_at: string;
  component_count: number;
  summary: { ok: number; part: number; miss: number; na: number; score_pct: number };
  items: NisReportItem[];
}

/* Action Center 실측 카드 — export_dashboard --findings 가 finding에서 생성.
   summary.actions 가 있으면 Overview가 이걸 렌더링, 없으면 i18n 데모 카드 폴백. */
export interface ActionItem {
  severity: SeverityKey;
  title: LocalizedText;
  desc: LocalizedText;
  effect: LocalizedText;
  effect2: LocalizedText;
  to: string;
}

/* 일반화 실험 플릿 요약 — experiments/workspaces/<ws>/summary.json
   (생성: scripts/export_workspace_summary.py → export_dashboard --workspaces) */
export interface WorkspaceSummary {
  id: string;
  name: string;
  exportedAt: string;
  gitCommit?: string;
  packages: number;
  components: number;
  ecosystems: Record<string, number>;
  findings: number;
  findingsBySeverity: Record<string, number>;
  findingsDetail: { package: string; finding: string; severity: string; confidence: number }[];
  nisScore: number | null;
  graphNodes: number;
  graphEdges: number;
  reachable: number;
  /** /data/ws/<id>/ 상세 데이터 존재 여부 (없으면 요약만 표시) */
  hasDetail?: boolean;
  productName?: string;
}

/* PDF 리포트 매니페스트 — dashboard/public/data/reports.json (export_dashboard.py --pdf) */
export type ReportKind = "nis-sbom" | "security" | "license";

export interface ReportFile {
  kind: ReportKind;
  title: { ko: string; en: string };
  file: string;
  pages: number;
  bytes: number;
}

export interface ReportManifest {
  generated_at: string;
  sbom_id: string;
  sbom_serial: string | null;
  source_sha256: string;
  reports: ReportFile[];
}
