import { useState } from "react";
import { Link } from "react-router-dom";
import { useWsApi } from "../api/WorkspaceContext";
import { getFindings, getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { HBars } from "../components/charts/HBars";
import { Donut } from "../components/charts/Donut";
import { Drawer } from "../components/Drawer";
import { Tap } from "../components/Tap";
import { Num } from "../components/Num";
import type { Finding, SeverityKey } from "../api/types";

const SEVN: Record<SeverityKey, string> = { crit: "CRITICAL", high: "HIGH", med: "MEDIUM", low: "LOW" };
const SEV_ORDER: SeverityKey[] = ["crit", "high", "med", "low"];

function countBy(list: Finding[]): Record<SeverityKey, number> {
  const c: Record<SeverityKey, number> = { crit: 0, high: 0, med: 0, low: 0 };
  list.forEach((f) => c[f.severity]++);
  return c;
}

export function Findings() {
  const { t, lang } = useI18n();
  const { data, error, loading, refetch } = useWsApi(getFindings);
  const summary = useWsApi(getSummary);
  const [tabChoice, setTab] = useState<"cve" | "cfg" | null>(null);
  const [sev, setSev] = useState<SeverityKey | null>(null);
  const [sel, setSel] = useState<{ f: Finding; isCve: boolean } | null>(null);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  /* 사용자가 고르기 전에는 내용이 있는 탭을 기본으로 (CVE 0건·행동 기반 n건이면 구성 건전성) */
  const tab = tabChoice ?? (data.cve.length === 0 && data.config.length > 0 ? "cfg" : "cve");
  const cveCounts = countBy(data.cve);
  const cfgCounts = countBy(data.config);
  const list = (tab === "cve" ? data.cve : data.config).filter((f) => !sev || f.severity === sev);
  const triageTotal = data.triage.reachable + data.triage.verifiedNotReachable + data.triage.needsEvidence;
  const topAffected = summary.data?.topAffected ?? [];
  const maxAffected = Math.max(1, ...topAffected.map((p) => p.findings));

  return (
    <>
      <PageHead code="FD·03" title={t("fdTitle")} sub={t("fdSub")} />
      <div className="grid">
        {/* HERO — severity bars (CVE | Behavior) + triage donut */}
        <section className="hero">
          <div className="hero-col">
            <div className="hero-lab">
              {lang === "ko" ? "심각도 · CVE 매칭 + 행동 기반" : "Severity · CVE match + behavior"}
              <span style={{ color: "var(--ink-3)", fontWeight: 500, letterSpacing: 0, textTransform: "none" }}>
                {lang === "ko" ? "막대 클릭 → 필터" : "click a bar to filter"}
              </span>
              <span className="more" style={{ cursor: "default" }}>
                <i style={{ display: "inline-block", width: 10, height: 10, background: "var(--crit)", marginRight: 4, verticalAlign: -1 }} />CVE
                <i style={{ display: "inline-block", width: 10, height: 10, background: "var(--crit)", margin: "0 4px 0 12px", verticalAlign: -1, opacity: .85, backgroundImage: "repeating-linear-gradient(135deg,rgba(255,255,255,.32) 0 3px,transparent 3px 6px)" }} />Behavior
              </span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 0 }}>
              {SEV_ORDER.map((k) => (
                <div
                  key={k}
                  className="tap"
                  role="button"
                  tabIndex={0}
                  aria-pressed={sev === k}
                  style={{ padding: "7px 8px", borderRadius: 6, border: "1px solid transparent", background: sev === k ? "var(--accent-wash)" : undefined }}
                  onClick={() => setSev(sev === k ? null : k)}
                  onKeyDown={(e) => { if (e.key === "Enter") setSev(sev === k ? null : k); }}
                >
                  <HBars
                    height={40}
                    max={Math.max(1, ...SEV_ORDER.map((s) => cveCounts[s] + cfgCounts[s]))}
                    rows={[{
                      key: k, label: SEVN[k], color: `var(--${k})`,
                      parts: [
                        { name: t("badgeCve"), value: cveCounts[k] },
                        { name: t("badgeBeh"), value: cfgCounts[k], tone: "hatch" },
                      ],
                    }]}
                  />
                </div>
              ))}
            </div>
            <div className="hero-sub" style={{ marginTop: 4 }}>
              <div><b><Num value={data.cve.length} /></b><span>{t("tabCve")}</span></div>
              <div><b><Num value={data.config.length} /></b><span>{t("tabCfg")}</span></div>
              <div><b style={{ color: "var(--crit)" }}><Num value={cveCounts.crit + cfgCounts.crit} /></b><span>{t("sevC")}</span></div>
            </div>
          </div>

          <div className="hero-col split">
            <div className="hero-lab">
              {t("fdTriageT")}
              <Link className="more" to="/impact">{t("openGraph")} →</Link>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 18, flexWrap: "wrap" }}>
              <div style={{ flex: "0 0 200px" }}>
                <Donut
                  size={200}
                  total={triageTotal}
                  subLabel={lang === "ko" ? "취약 구성요소" : "vulnerable comps"}
                  segments={[
                    { name: t("stReach"), value: data.triage.reachable, color: "var(--crit)" },
                    { name: t("stNotReach"), value: data.triage.verifiedNotReachable, color: "var(--good)" },
                    { name: t("stNeeds"), value: data.triage.needsEvidence, color: "var(--med)" },
                  ]}
                />
              </div>
              <div className="sev-summary" style={{ flex: 1, minWidth: 150 }}>
                <div className="sev-line"><i style={{ background: "var(--crit)" }} /><span>{t("stReach")}</span><b>{data.triage.reachable}</b></div>
                <div className="sev-line"><i style={{ background: "var(--good)" }} /><span>{t("stNotReach")}</span><b>{data.triage.verifiedNotReachable}</b></div>
                <div className="sev-line"><i style={{ background: "var(--med)" }} /><span>{t("stNeeds")}</span><b>{data.triage.needsEvidence}</b></div>
              </div>
            </div>
            {topAffected.length > 0 && (
              <>
                <div className="sec-lab" style={{ margin: "6px 0 6px" }}>{t("topAffT")}</div>
                <div className="top-pkgs" style={{ marginTop: 0 }}>
                  {topAffected.slice(0, 4).map((p, i) => (
                    <div className="top-pkg" key={p.name}>
                      <span className="mono" style={{ flex: "0 0 150px", overflow: "hidden", textOverflow: "ellipsis" }}>{p.name}</span>
                      <span className="track"><i className="grow-x" style={{ width: `${(p.findings / maxAffected) * 100}%`, animationDelay: `${i * 80}ms` }} /></span>
                      <b>{p.findings}</b>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </section>

        {/* List */}
        <div className="span-12">
          <div className="tabs" role="tablist" style={{ alignItems: "center" }}>
            <button className="tab" role="tab" aria-selected={tab === "cve"} onClick={() => setTab("cve")}>
              <span>{t("tabCve")}</span> <span className="cnt">{data.cve.length}</span>
            </button>
            <button className="tab" role="tab" aria-selected={tab === "cfg"} onClick={() => setTab("cfg")}>
              <span>{t("tabCfg")}</span> <span className="cnt">{data.config.length}</span>
            </button>
            <span
              className="hint"
              title={t("hybridHint")}
              style={{ marginLeft: "auto", fontSize: 11.5, color: "var(--ink-3)", cursor: "help", paddingBottom: 8, display: "inline-flex", alignItems: "center", gap: 6 }}
            >
              <i style={{ display: "inline-grid", placeItems: "center", width: 15, height: 15, borderRadius: "50%", border: "1px solid var(--border-strong)", fontStyle: "normal", fontSize: 9.5, fontWeight: 800 }}>i</i>
              {lang === "ko" ? "하이브리드 진단" : "hybrid diagnostics"}
            </span>
            {sev && (
              <button className="chip" style={{ marginLeft: 10, marginBottom: 6 }} aria-pressed onClick={() => setSev(null)}>
                {SEVN[sev]} ×
              </button>
            )}
          </div>

          {list.map((f, i) => {
            const isCve = tab === "cve";
            return (
              <Tap key={`${tab}-${f.id}`} className="frow" style={{ "--i": i } as React.CSSProperties} onClick={() => setSel({ f, isCve })} hint={t("fdRowHint")} label={f.title[lang]}>
                <span className="stripe" style={{ background: `var(--${f.severity})` }} />
                <span className={`badge ${f.severity}`}>{SEVN[f.severity]}</span>
                <span className="f-t">
                  {f.title[lang]}
                  <small>
                    <b>{f.pkg}</b>
                    {isCve && f.cve && <> · {f.cve}</>}
                    {" · "}{f.id}
                  </small>
                </span>
                {isCve && f.cvss
                  ? <span className="cvss" style={{ background: `var(--${f.severity}-wash)`, color: `var(--${f.severity})` }}>CVSS {f.cvss}</span>
                  : <span className="badge plain type-beh">{t("badgeBeh")}</span>}
                <span className={`badge ${f.status.cls} plain`}>{f.status.label[lang]}</span>
              </Tap>
            );
          })}
          {list.length === 0 && (
            <div className="card" style={{ textAlign: "center", color: "var(--ink-3)", padding: 28 }}>
              {lang === "ko" ? "조건에 맞는 진단이 없습니다" : "No findings match the current filter"}
            </div>
          )}
        </div>
      </div>

      <Drawer
        open={sel != null}
        onClose={() => setSel(null)}
        eyebrow={sel ? <>{SEVN[sel.f.severity]} · {sel.isCve ? t("badgeCve") : t("badgeBeh")} · {sel.f.id}</> : null}
        title={sel?.f.title[lang] ?? ""}
      >
        {sel && (
          <>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 14 }}>
              <span className={`badge ${sel.f.severity}`}>{SEVN[sel.f.severity]}</span>
              <span className={`badge ${sel.f.status.cls} plain`}>{sel.f.status.label[lang]}</span>
              {sel.isCve && sel.f.cvss && (
                <span className="cvss" style={{ background: `var(--${sel.f.severity}-wash)`, color: `var(--${sel.f.severity})` }}>CVSS {sel.f.cvss}</span>
              )}
            </div>
            <p>{sel.f.desc[lang]}</p>
            <dl className="kv">
              <dt>{lang === "ko" ? "패키지" : "Package"}</dt><dd><b>{sel.f.pkg}</b></dd>
              {sel.isCve && sel.f.cve && <><dt>CVE</dt><dd className="mono">{sel.f.cve}</dd></>}
              {sel.isCve && sel.f.fix && <><dt>{t("fdFix")}</dt><dd style={{ color: "var(--good)" }}>{sel.f.fix[lang]}</dd></>}
              <dt>{t("fdFile")}</dt><dd className="mono">{sel.f.file[lang]}</dd>
              <dt>{t("fdConf")}</dt>
              <dd>
                <div className="conf-mini" style={{ width: "100%" }}>
                  <span>{sel.f.confidence}%</span>
                  <div className="bar"><i className="grow-x" style={{ width: `${sel.f.confidence}%` }} /></div>
                </div>
              </dd>
            </dl>
            <div className="sec-lab">{lang === "ko" ? "바로가기" : "Go to"}</div>
            <div style={{ display: "flex", gap: 8 }}>
              <Link className="btn" style={{ flex: 1 }} to="/impact" onClick={() => setSel(null)}>{t("openGraph")}</Link>
              <Link className="btn" style={{ flex: 1 }} to="/sbom" onClick={() => setSel(null)}>SBOM</Link>
            </div>
          </>
        )}
      </Drawer>
    </>
  );
}
