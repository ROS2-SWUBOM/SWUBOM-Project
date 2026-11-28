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
  /* pending: 이 워크스페이스의 SCTS 가 아직 산출되지 않음 — 숫자 필드는 자리 채움이라 화면에 쓰면 안 된다 */
  status?: "measured" | "pending";
  /* 외부(민서) 계산값을 받은 경우: 2factor = 기존 화면, v2.1 = 6요소 막대 (behavior/impact 는 자리 채움) */
  model?: "2factor" | "v2.1";
  factors?: SctsFactor[];
  source?: string;
}

export interface SctsFactor {
  key: string;
  label: LocalizedText;
  value: number;
  weight: number;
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
  /* false: 분석 범위 밖이라 수집하지 않음 (runtimeSurface 의 0 은 자리 채움) */
  runtimeSurfaceMeasured?: boolean;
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

/* finding·file 은 CRG v3 (scripts/export_crg_v3_dashboard.py) 에서만 나온다 */
export type GraphNodeType = "comp" | "exe" | "node" | "topic" | "crit" | "finding" | "file";

export interface GraphNode {
  id: string;
  x: number;
  y: number;
  type: GraphNodeType;
  label: string;
  sub?: string;
  vuln?: boolean;
}

/* CRG v3 상태값 — CRG 출력 필드를 그대로 표시한다 (대시보드에서 다시 계산하지 않음) */
export type VerificationStatus = "CONFIRMED" | "POSSIBLE" | "UNRESOLVED";
export type ObservationStatus = "RUNTIME_ONLY" | "STATIC_ONLY" | "BOTH" | "NOT_ASSESSED";

export interface EvidenceRef {
  type: string;
  artifact: string;
  locator: string;
  observed: boolean;
  validation: "VERIFIED" | "UNVERIFIED";
  runId: string | null;
  collectedAt: string | null;
}

export interface GraphEdge {
  from: string;
  to: string;
  paths: number[];
  /* CRG v3 전용 (demo 데이터에는 없음) */
  kind?: string;
  verification?: VerificationStatus;
  observation?: ObservationStatus;
  confidence?: number;
  evidence?: EvidenceRef[];
}

export interface ImpactPath {
  k: number;
  confidence: number;
  verdict: { cls: BadgeCls; label: LocalizedText };
  route: string;
  steps: { en: [string, string][]; ko: [string, string][] };
  /* CRG v3 전용 */
  finding?: string;
  role?: "best" | "alternative";
  evidenceStatus?: VerificationStatus;
  distance?: number;
  target?: string;
}

export interface ImpactFinding {
  reportId: string;
  findingId: string;
  pkg: string;
  severity: string;
  impactStatus: string;
  impactScore: number;
  riskBand: string;
  evidenceStatus: VerificationStatus;
  factor: Record<string, number>;
  file: string;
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
  /* 없으면 demo (손으로 만든 예시 그래프) */
  kind?: "demo" | "crg_v3";
  findings?: ImpactFinding[];
  edgeSummary?: {
    total: number;
    verification: Partial<Record<VerificationStatus, number>>;
    observation: Partial<Record<ObservationStatus, number>>;
    validation: Partial<Record<"VERIFIED" | "UNVERIFIED", number>>;
  };
  analysisMode?: string;
  runtimeCapture?: { coverage: string | null; phase: string | null; startedAt: string | null; finishedAt: string | null };
  limitations?: string[];
  source?: {
    branch: string; commit: string; path: string; condition: string; model: string;
    run: string; identicalRuns: number; stage5Sha256: string; graphSha256: string;
  };
  /* P1: Gazebo 실측 (CRG 출력 아님) */
  behavior?: {
    change: Record<string, string>;
    scenarios: Record<string, { cmdVelP95: number; runs: { run: string; cmdVelP95: number; goalTimeS: number | null; navigation: string }[] }>;
    p95ReductionPct: number;
    source: string;
    video?: { src: string; sha256: string; source: string; poster?: string };
  };
  /* P1: LLM 설명 (재희 R4 재검증) */
  llm?: {
    run: string; summary: string; limitations: string[]; model: string; temperature: number;
    runsPassed: number; runsFailed: number;
    linkedTop: [number, number]; linkedAlt: [number, number]; rawTop: [number, number]; rawAlt: [number, number];
    source: string;
  };
  /* P1: 은아 재검증 지표 (B3) */
  validation?: {
    conditions: ({ condition: string; runtime: boolean; consumerMap: boolean; processBinding: boolean } & ValMetric)[];
    evaluations: ({ evaluation: string; runs: number; findings: number } & ValMetric)[];
    b2EqualsB3: boolean;
    source: string;
  };
}

export interface ValMetric {
  tp: number; positive_abstention: number; recall: number; f1: number; precision: number | null; decision_coverage: number;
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
