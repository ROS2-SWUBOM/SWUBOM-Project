import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../api/useApi";
import { getFindings } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import type { Finding, SeverityKey } from "../api/types";

const SEVN: Record<SeverityKey, string> = { crit: "CRITICAL", high: "HIGH", med: "MEDIUM", low: "LOW" };
const SEV_ORDER: SeverityKey[] = ["crit", "high", "med", "low"];

function FindingCard({ f, isCve }: { f: Finding; isCve: boolean }) {
  const { t, lang } = useI18n();
  return (
    <div className="finding">
      <span className="finding-stripe" style={{ background: `var(--${f.severity})` }} />
      <div>
        <h4>
          <span className={`badge ${f.severity}`}>{SEVN[f.severity]}</span>
          <span className={`badge plain ${isCve ? "type-cve" : "type-beh"}`}>
            {isCve ? t("badgeCve") : t("badgeBeh")}
          </span>
          {f.title[lang]}
          <span className="fid">{f.id}</span>
        </h4>
        <p>{f.desc[lang]}</p>
        <div className="finding-meta">
          <span>{lang === "ko" ? "패키지" : "Package"} <b>{f.pkg}</b></span>
          {isCve && (
            <>
              <span>CVE <b className="mono">{f.cve}</b></span>
              <span style={{ color: "var(--good)" }}>{f.fix?.[lang]}</span>
            </>
          )}
          <span className="mono" style={{ color: "var(--ink-3)" }}>{f.file[lang]}</span>
        </div>
      </div>
      <div className="finding-side">
        {isCve && (
          <span className="cvss" style={{ background: `var(--${f.severity}-wash)`, color: `var(--${f.severity})` }}>
            CVSS {f.cvss}
          </span>
        )}
        <span className={`badge ${f.status.cls} plain`}>{f.status.label[lang]}</span>
        <div className="conf-mini">
          <span>{lang === "ko" ? "신뢰도" : "confidence"} {f.confidence}%</span>
          <div className="bar"><i style={{ width: `${f.confidence}%` }} /></div>
        </div>
      </div>
    </div>
  );
}

export function Findings() {
  const { t } = useI18n();
  const { data, error, loading, refetch } = useApi(getFindings);
  const [tab, setTab] = useState<"cve" | "cfg">("cve");

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const list = tab === "cve" ? data.cve : data.config;
  const counts: Record<SeverityKey, number> = { crit: 0, high: 0, med: 0, low: 0 };
  list.forEach((f) => counts[f.severity]++);
  const maxCount = Math.max(...Object.values(counts), 1);

  return (
    <>
      <PageHead code="FD·03" title={t("fdTitle")} sub={t("fdSub")} />
      <div className="grid">
        <div className="span-8">
          <p className="hybrid-hint">
            <i style={{ background: "var(--accent)" }} aria-hidden="true" />
            <i style={{ background: "var(--c-apt)" }} aria-hidden="true" />
            {t("hybridHint")}
          </p>
          <div className="tabs" role="tablist">
            <button className="tab" role="tab" aria-selected={tab === "cve"} onClick={() => setTab("cve")}>
              <span>{t("tabCve")}</span> <span className="cnt">{data.cve.length}</span>
            </button>
            <button className="tab" role="tab" aria-selected={tab === "cfg"} onClick={() => setTab("cfg")}>
              <span>{t("tabCfg")}</span> <span className="cnt">{data.config.length}</span>
            </button>
          </div>
          {list.map((f) => <FindingCard key={f.id} f={f} isCve={tab === "cve"} />)}
        </div>

        <div className="span-4">
          <div className="card">
            <div className="card-head"><h2>{t("fdSumT")}</h2><span className="hint">{t("fdSumH")}</span></div>
            <div className="sev-summary">
              {SEV_ORDER.map((k) => (
                <div className="sev-line" key={k}>
                  <i style={{ background: `var(--${k})` }} />
                  {SEVN[k]}
                  <span className="track">
                    <i style={{ width: `${(counts[k] / maxCount) * 100}%`, background: `var(--${k})` }} />
                  </span>
                  <b>{counts[k]}</b>
                </div>
              ))}
            </div>
            <div className="sec-lab" style={{ marginTop: 18 }}>{t("triageT")}</div>
            <div className="sev-line" style={{ marginBottom: 6 }}>
              <i style={{ background: "var(--good)" }} /><span>{t("stNotReach")}</span><b>{data.triage.verifiedNotReachable}</b>
            </div>
            <div className="sev-line" style={{ marginBottom: 6 }}>
              <i style={{ background: "var(--crit)" }} /><span>{t("stReach")}</span><b>{data.triage.reachable}</b>
            </div>
            <div className="sev-line">
              <i style={{ background: "var(--med)" }} /><span>{t("stNeeds")}</span><b>{data.triage.needsEvidence}</b>
            </div>
          </div>

          <div className="card" style={{ marginTop: 16, background: "linear-gradient(135deg,var(--accent-wash),transparent 65%)" }}>
            <div className="card-head"><h2>{t("prioT")}</h2></div>
            <p style={{ margin: 0, fontSize: 12.5, color: "var(--ink-2)", lineHeight: 1.6 }}>{t("prioP")}</p>
            <Link className="btn" style={{ marginTop: 12 }} to="/impact">{t("openGraph")}</Link>
          </div>
        </div>
      </div>
    </>
  );
}
