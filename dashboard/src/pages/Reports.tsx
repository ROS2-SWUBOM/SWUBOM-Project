import { useState } from "react";
import { useWorkspace, useWsApi } from "../api/WorkspaceContext";
import { getFindings, getImpact, getReports, getSummary, reportPdfUrl } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { IconDownload } from "../components/icons";
import { downloadSbom } from "../utils/exportSbom";
import type { ReportKind, SeverityKey } from "../api/types";
import { sctsGrade } from "../utils/sctsGrade";
import { formatKst } from "../utils/time";

/* 리포트 유형 셀렉트 → PDF 종류 (업계 표준 3축: SBOM 인벤토리 · 취약점/VEX · 라이선스 고지) */
const REPORT_TYPES = [
  { key: "rpT1", kind: "nis-sbom" },
  { key: "rpT2", kind: "security" },
  { key: "rpT3", kind: "license" },
] as const;
type ReportTypeKey = (typeof REPORT_TYPES)[number]["key"];
const REPORT_TYPE_KIND: Record<ReportTypeKey, ReportKind> = { rpT1: "nis-sbom", rpT2: "security", rpT3: "license" };

/* 보고서 지면(밝은 종이)용 심각도 배지 팔레트 — 다크 토큰과 분리 */
const P_BADGE: Record<SeverityKey, { bg: string; c: string; label: string }> = {
  crit: { bg: "#FBE2EB", c: "#B01E55", label: "CRITICAL" },
  high: { bg: "#F1E4FC", c: "#7A22C4", label: "HIGH" },
  med: { bg: "#E3E8FA", c: "#3346A8", label: "MEDIUM" },
  low: { bg: "#DDF3EC", c: "#0E8F72", label: "LOW" },
};

export function Reports() {
  const { t, lang } = useI18n();
  const { ws, fleet, setWs } = useWorkspace();
  const summaryApi = useWsApi(getSummary);
  const findingsApi = useWsApi(getFindings);
  const reportsApi = useWsApi(getReports);
  const impactApi = useWsApi(getImpact);
  const [reportType, setReportType] = useState<ReportTypeKey>("rpT1");
  const [detail, setDetail] = useState(2);
  const [inc, setInc] = useState({ appendix: true, recs: true, paths: true, lictext: false });
  const [gen, setGen] = useState<{ busy: boolean; msg: string | null; err: boolean }>({ busy: false, msg: null, err: false });

  if (summaryApi.loading || findingsApi.loading) return <PageLoading />;
  if (summaryApi.error || !summaryApi.data) return <PageError error={summaryApi.error} onRetry={summaryApi.refetch} />;
  if (findingsApi.error || !findingsApi.data) return <PageError error={findingsApi.error} onRetry={findingsApi.refetch} />;

  const { scan, kpi, trust, severity, reachability } = summaryApi.data;
  const sevMax = Math.max(severity.critical, severity.high, severity.medium, severity.low, 1);
  const topCve = findingsApi.data.cve.slice(0, 3);
  const genAt = formatKst(scan.scannedAt);
  const sctsPending = trust.status === "pending";
  /* CRG v3 워크스페이스는 경로 근거 수준(POSSIBLE 등)을 함께 밝힌다 */
  const v3Paths = impactApi.data?.kind === "crg_v3" ? impactApi.data.paths : [];
  const pathLevel = v3Paths.length ? [...new Set(v3Paths.map((p) => p.evidenceStatus).filter(Boolean))].join("/") : "";
  const pdfKind = REPORT_TYPE_KIND[reportType];
  const pdf = reportsApi.data?.reports.find((r) => r.kind === pdfKind) ?? null;
  /* PDF 매니페스트(reports.json)가 없는 워크스페이스 — 이 VM 에는 실시간 API 산출물도 없으므로 버튼을 미리 막고 이유를 보여준다 */
  const noManifest = !reportsApi.loading && !reportsApi.data;
  const pdfTitle = !pdf ? t("rpPdfNA") : `${pdf.title[lang]} · ${pdf.pages}p · ${(pdf.bytes / 1024 / 1024).toFixed(1)} MB`;

  /* PDF 는 요청 시점에 API 가 파이프라인 산출물(output/<ws>/)로 즉석 렌더링한다.
     API 가 꺼져 있으면 export 시점에 만들어 둔 정적 PDF 로 폴백. */
  const generatePdf = async () => {
    const q = new URLSearchParams({ detail: String(detail), appendix: inc.appendix ? "1" : "0", recs: inc.recs ? "1" : "0", paths: inc.paths ? "1" : "0", lictext: inc.lictext ? "1" : "0" });
    setGen({ busy: true, msg: null, err: false });
    const t0 = performance.now();
    /* 실패 원인을 구분한다: API 미실행(네트워크 오류·프록시 5xx) vs API 는 떴지만 이 워크스페이스 산출물(output/<ws>/) 없음(404) */
    let reason: "down" | "noOutput" | "other" = "other";
    try {
      const res = await fetch(`/api/reports/${encodeURIComponent(ws)}/${pdfKind}.pdf?${q}`);
      if (!res.ok) {
        reason = res.status === 404 ? "noOutput" : res.status >= 500 ? "down" : "other";
        throw new Error(`API ${res.status}`);
      }
      if (!(res.headers.get("Content-Type") ?? "").includes("pdf")) { reason = "down"; throw new Error("not a pdf"); }
      const blob = await res.blob();
      const cd = res.headers.get("Content-Disposition") ?? "";
      const m = /filename\*=UTF-8''([^;]+)/.exec(cd) ?? /filename="([^"]+)"/.exec(cd);
      const name = m ? decodeURIComponent(m[1]) : `${ws}_${pdfKind}.pdf`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = name; a.click(); URL.revokeObjectURL(url);
      const pages = res.headers.get("X-Report-Pages"); const ms = Math.round(performance.now() - t0);
      setGen({ busy: false, msg: lang === "ko" ? `실시간 생성 완료 · ${pages}p · ${ms}ms` : `Generated live · ${pages}p · ${ms}ms`, err: false });
    } catch (e) {
      if (e instanceof TypeError) reason = "down";
      const why = t(reason === "noOutput" ? "rpWhyNoOutput" : reason === "down" ? "rpWhyDown" : "rpWhyOther");
      if (pdf) {
        /* 정적 PDF 제공은 정상 경로다 — 오류(빨간색)로 보이지 않게 한다 */
        const a = document.createElement("a"); a.href = reportPdfUrl(ws, pdf.file); a.download = pdf.file; a.click();
        const at = reportsApi.data ? formatKst(reportsApi.data.generated_at) : "—";
        setGen({ busy: false, msg: t("rpStaticServed").replace("{at}", at).replace("{why}", why), err: false });
      } else {
        setGen({ busy: false, msg: t("rpNoPdfFail").replace("{why}", why), err: true });
      }
    }
  };

  return (
    <>
      <PageHead code="RP·06" title={t("rpTitle")} sub={t("rpSub")} />
      <div className="grid">
        <div className="card span-12 rp-bar">
          <div className="form-row">
            <label htmlFor="rWs">{t("rpWs")}</label>
            <select className="select" id="rWs" value={ws} onChange={(e) => setWs(e.target.value)}>
              {fleet.map((w) => <option key={w.id} value={w.id}>{`${w.name} (${w.id})`}</option>)}
            </select>
          </div>
          <div className="form-row">
            <label htmlFor="rType">{t("rpType")}</label>
            <select className="select" id="rType" value={reportType} onChange={(e) => setReportType(e.target.value as ReportTypeKey)}>
              {REPORT_TYPES.map((r) => <option key={r.key} value={r.key}>{t(r.key)}</option>)}
            </select>
          </div>
          <div className="form-row">
            <label htmlFor="rDetail">{t("rpDetail")}</label>
            <input type="range" className="range" id="rDetail" min={1} max={3} value={detail} onChange={(e) => setDetail(Number(e.target.value))} />
            <div className="range-labs"><span>{t("rpD1")}</span><span>{t("rpD2")}</span><span>{t("rpD3")}</span></div>
          </div>
          <details className="rp-inc">
            <summary>{t("rpInc")} ▾</summary>
            <div>
              <label className="check"><input type="checkbox" checked={inc.appendix} onChange={(e) => setInc({ ...inc, appendix: e.target.checked })} /> <span>{t("rpI1")}</span></label>
              <label className="check"><input type="checkbox" checked={inc.recs} onChange={(e) => setInc({ ...inc, recs: e.target.checked })} /> <span>{t("rpI2")}</span></label>
              <label className="check"><input type="checkbox" checked={inc.paths} onChange={(e) => setInc({ ...inc, paths: e.target.checked })} /> <span>{t("rpI3")}</span></label>
              <label className="check"><input type="checkbox" checked={inc.lictext} onChange={(e) => setInc({ ...inc, lictext: e.target.checked })} /> <span>{t("rpI4")}</span></label>
            </div>
          </details>
          <div className="rp-actions">
            <button className="btn" onClick={() => downloadSbom(ws)}>{t("sbExport")}</button>
            <button className="btn primary" onClick={generatePdf} disabled={gen.busy || noManifest} title={noManifest ? t("rpNoPdf") : pdf ? pdfTitle : undefined} aria-busy={gen.busy}>
              <IconDownload />{gen.busy ? (lang === "ko" ? "생성 중…" : "Generating…") : t("rpGen")}
            </button>
            {gen.msg && <span className={"rp-status" + (gen.err ? " err" : "")} role="status">{gen.msg}</span>}
            {!gen.msg && noManifest && <span className="rp-status" role="status">{t("rpNoPdf")}</span>}
          </div>
        </div>

        <div className="span-12">
          <div className="paper">
            <div className="paper-head">
              <div>
                <h3>{t("ppTitle")}</h3>
                <div className="p-sub">
                  <span>{scan.workspace} · ROS 2 {scan.rosDistro} · {scan.os} · </span>
                  {lang === "ko" ? `생성일 ${genAt} KST` : `Generated ${genAt} KST`}
                </div>
              </div>
              <div className="p-brand"><i />SWUBOM</div>
            </div>
            <div className="p-sec">{t("ppExecT")}</div>
            <p style={{ margin: 0 }}>
              {lang === "ko"
                ? `${kpi.packages}개 패키지(${kpi.components}개 구성요소) 중 ${kpi.openFindings}건의 진단이 미해결 상태입니다. 핵심 제어 인터페이스까지 도달 가능한 경로가 있는 구성요소는 ${reachability.reachable}개입니다.`
                  + (pathLevel ? ` 경로 근거 수준은 ${pathLevel}이며 확정된 경로가 아닙니다.` : "")
                  + (reachability.verifiedNotReachable > 0 ? ` 격리가 검증된 구성요소 ${reachability.verifiedNotReachable}개에는 SCTS 감점 완화가 적용되었습니다.` : "")
                  + (sctsPending ? " 이 워크스페이스의 SCTS는 아직 산출되지 않았습니다." : "")
                : `Of ${kpi.packages} packages (${kpi.components} components), ${kpi.openFindings} findings remain open. ${reachability.reachable} components have a reachable path to a critical control interface.`
                  + (pathLevel ? ` Path evidence level is ${pathLevel}; these paths are not confirmed.` : "")
                  + (reachability.verifiedNotReachable > 0 ? ` Deduction relief is applied for ${reachability.verifiedNotReachable} components with verified isolation.` : "")
                  + (sctsPending ? " SCTS has not been computed for this workspace yet." : "")}
            </p>
            <div className="p-stats">
              <div className="p-stat"><b>{kpi.packages}</b><span>{t("ppS1")}</span></div>
              <div className="p-stat"><b>{kpi.openFindings}</b><span>{t("ppS2")}</span></div>
              <div className="p-stat"><b>{reachability.reachable}</b><span>{t("ppS3")}</span></div>
              {trust.status === "pending"
                ? <div className="p-stat"><b style={{ color: "#64748B" }}>—</b><span>SCTS · {t("scPending")}</span></div>
                : <div className="p-stat"><b style={{ color: "#2563EB" }}>{trust.scts.toFixed(2)}</b><span>SCTS · {sctsGrade(trust.scts).label}</span></div>}
            </div>
            <div className="p-sec">{t("ppBarsT")}</div>
            <div className="p-bars">
              <div className="p-bar"><b>{severity.critical}</b><i style={{ height: `${(severity.critical / sevMax) * 80}%`, background: "#D6336C" }} /></div>
              <div className="p-bar"><b>{severity.high}</b><i style={{ height: `${(severity.high / sevMax) * 80}%`, background: "#9333EA" }} /></div>
              <div className="p-bar"><b>{severity.medium}</b><i style={{ height: `${(severity.medium / sevMax) * 80}%`, background: "#4056C9" }} /></div>
              <div className="p-bar"><b>{severity.low}</b><i style={{ height: `${(severity.low / sevMax) * 80}%`, background: "#0E8F72" }} /></div>
            </div>
            <div className="p-bar-labs">
              <span>{t("sevC")}</span><span>{t("sevH")}</span><span>{t("sevM")}</span><span>{t("sevL")}</span>
            </div>
            <div className="p-sec">{t("ppTopT")}</div>
            <table>
              <thead>
                <tr>
                  <th>{t("thPkg")}</th><th>CVE</th><th>{t("thSev")}</th>
                  <th>CVSS</th><th>{t("thReach")}</th><th>{t("thFix")}</th>
                </tr>
              </thead>
              <tbody>
                {topCve.map((f) => (
                  <tr key={f.id}>
                    <td>{f.pkg}</td>
                    <td style={{ fontFamily: "var(--mono)" }}>{f.cve}</td>
                    <td><span className="p-badge" style={{ background: P_BADGE[f.severity].bg, color: P_BADGE[f.severity].c }}>{P_BADGE[f.severity].label}</span></td>
                    <td>{f.cvss}</td>
                    <td>{f.status.label[lang]}</td>
                    <td>{f.fix?.[lang] ?? "—"}</td>
                  </tr>
                ))}
                {topCve.length === 0 && (
                  <tr><td colSpan={6} style={{ textAlign: "center", color: "var(--paper-ink-2)" }}>
                    {lang === "ko" ? "매칭된 CVE가 없습니다" : "No CVEs matched"}
                  </td></tr>
                )}
              </tbody>
            </table>
            <div className="p-foot">
              <span>SWUBOM v1.4 · CycloneDX 1.5 · NIS-SBOM v1.0 mapped</span>
              <span>{t("ppPage")}</span>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
