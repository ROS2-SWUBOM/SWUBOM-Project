import { useMemo, useState } from "react";
import { useWorkspace, useWsApi } from "../api/WorkspaceContext";
import { getPackages, getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { Slideover } from "../components/Slideover";
import { NisTile } from "../components/NisCompliance";
import { StackedBar } from "../components/charts/StackedBar";
import { Num } from "../components/Num";
import { IconDownload, IconSearch } from "../components/icons";
import { downloadSbom } from "../utils/exportSbom";
import type { Ecosystem, SbomPackage } from "../api/types";

const ECO_LABEL: Record<Ecosystem, string> = { ros: "ROS", apt: "apt", pip: "pip", unknown: "unknown" };
const ECO_TAG: Record<Ecosystem, string> = { ros: "ros", apt: "apt", pip: "pip", unknown: "unk" };
const ECO_COLOR: Record<Ecosystem, string> = {
  ros: "var(--c-ros)", apt: "var(--c-apt)", pip: "var(--c-pip)", unknown: "var(--c-unk)",
};

const INTEG_BADGE: Record<SbomPackage["integrity"], { cls: string; label: string; rank: number }> = {
  verified: { cls: "ok", label: "Verified", rank: 0 },
  unsigned: { cls: "med", label: "Unsigned", rank: 1 },
  missing: { cls: "high", label: "No Evidence", rank: 2 },
  tampered: { cls: "crit", label: "Tampered", rank: 3 },
};

const COPYLEFT = /GPL|LGPL|AGPL|MPL|EPL/i;
const PAGE_SIZE = 25;

type SortKey = "name" | "version" | "ecosystem" | "license" | "integrity";

function compare(a: SbomPackage, b: SbomPackage, key: SortKey): number {
  if (key === "integrity") return INTEG_BADGE[a.integrity].rank - INTEG_BADGE[b.integrity].rank;
  return String(a[key]).localeCompare(String(b[key]), undefined, { numeric: true });
}

export function Sbom() {
  const { t, lang } = useI18n();
  const { ws } = useWorkspace();
  const { data, error, loading, refetch } = useWsApi(getPackages);
  const summary = useWsApi(getSummary);
  const [eco, setEco] = useState<Ecosystem | null>(null);
  const [licOpen, setLicOpen] = useState(false);
  const [lic, setLic] = useState<string | null>(null); // 라이선스명 또는 "copyleft"
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "name", dir: 1 });
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<SbomPackage | null>(null);

  const pkgs = useMemo(() => data ?? [], [data]);

  /* 데이터에서 라이선스 칩 도출: 빈도순 상위 4개 + 카피레프트 그룹 */
  const licenseChips = useMemo(() => {
    const counts = new Map<string, number>();
    pkgs.forEach((p) => {
      if (p.license !== "—") counts.set(p.license, (counts.get(p.license) ?? 0) + 1);
    });
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4);
  }, [pkgs]);
  const copyleftCount = useMemo(() => pkgs.filter((p) => COPYLEFT.test(p.license)).length, [pkgs]);
  const ecoCounts = useMemo(() => {
    const c: Record<Ecosystem, number> = { ros: 0, apt: 0, pip: 0, unknown: 0 };
    pkgs.forEach((p) => c[p.ecosystem]++);
    return c;
  }, [pkgs]);
  const integCounts = useMemo(() => {
    const c = { verified: 0, unsigned: 0, missing: 0, tampered: 0 };
    pkgs.forEach((p) => c[p.integrity]++);
    return c;
  }, [pkgs]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    let rows = pkgs;
    if (eco) rows = rows.filter((p) => p.ecosystem === eco);
    if (lic === "copyleft") rows = rows.filter((p) => COPYLEFT.test(p.license));
    else if (lic) rows = rows.filter((p) => p.license === lic);
    if (q) {
      rows = rows.filter((p) =>
        [p.name, p.purl, p.license, p.version].some((v) => v.toLowerCase().includes(q)),
      );
    }
    return [...rows].sort((a, b) => compare(a, b, sort.key) * sort.dir);
  }, [pkgs, eco, lic, query, sort]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, pageCount - 1);
  const visible = filtered.slice(safePage * PAGE_SIZE, (safePage + 1) * PAGE_SIZE);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const setFilter = (fn: () => void) => { fn(); setPage(0); };
  const toggleSort = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === 1 ? -1 : 1 } : { key, dir: 1 }));

  const HEADERS: { key: SortKey; label: string }[] = [
    { key: "name", label: t("thPkg") },
    { key: "version", label: t("thVer") },
    { key: "ecosystem", label: t("thEco") },
    { key: "license", label: t("thLic") },
    { key: "integrity", label: t("thInteg") },
  ];

  return (
    <>
      <PageHead
        code="SB·02"
        title={t("sbTitle")}
        sub={
          <>
            {pkgs.length}{lang === "ko" ? "" : " "}{t("sbSub")}{" "}
            <span className="mono">package.xml + rosdep + colcon install/</span>{" "}
            <span className="badge ok plain" style={{ cursor: "help" }} title={t("sbAnalyzedTip")}>{t("sbAnalyzedBadge")}</span>
          </>
        }
        actions={
          <button className="btn" onClick={() => downloadSbom(ws, pkgs)}>
            <IconDownload />{t("sbExport")}
          </button>
        }
      />

      {/* HERO — composition · integrity · runtime surface · NIS tile */}
      <div className="grid" style={{ marginBottom: 16 }}>
        <section className="hero cols-8" style={{ minHeight: 0 }}>
          <div className="hero-col">
            <div className="hero-lab">
              {t("sbHeroT")} · {summary.data
                ? `${summary.data.ecosystems.ros + summary.data.ecosystems.apt + summary.data.ecosystems.pip + summary.data.ecosystems.unknown} ${t("ecoH")}`
                : pkgs.length}
            </div>
            <StackedBar
              label={t("ecoT")}
              height={52}
              segments={(Object.keys(ECO_LABEL) as Ecosystem[]).map((e) => ({
                name: e === "unknown" ? t("unknown") : ECO_LABEL[e],
                value: summary.data ? summary.data.ecosystems[e] : ecoCounts[e],
                color: ECO_COLOR[e],
              })).filter((s) => s.value > 0)}
            />
            <div className="hero-lab" style={{ marginTop: 6 }}>{t("sbIntegT")}</div>
            <StackedBar
              label={t("sbIntegT")}
              height={40}
              segments={[
                { name: "Verified", value: integCounts.verified, color: "var(--good)" },
                { name: "Unsigned", value: integCounts.unsigned, color: "var(--med)" },
                { name: "No Evidence", value: integCounts.missing, color: "var(--high)" },
                { name: "Tampered", value: integCounts.tampered, color: "var(--crit)" },
              ].filter((s) => s.value > 0)}
            />
            {summary.data && summary.data.runtimeSurfaceMeasured === false && (
              <p className="hero-note" style={{ marginTop: 6, fontSize: 11.5, color: "var(--ink-3)" }}>{t("rtOutOfScope")}</p>
            )}
            {summary.data && summary.data.runtimeSurfaceMeasured !== false && (
              <div className="hero-sub" style={{ marginTop: 6 }}>
                <div><b><Num value={summary.data.runtimeSurface.executables} /></b><span>{t("rtExe")}</span></div>
                <div><b><Num value={summary.data.runtimeSurface.libraries} format={(v) => Math.round(v).toLocaleString()} /></b><span>{t("rtLib")}</span></div>
                <div><b><Num value={summary.data.runtimeSurface.launchFiles} /></b><span>{t("rtLaunch")}</span></div>
                <div><b><Num value={summary.data.runtimeSurface.pluginLibs} /></b><span>{t("rtPlugin")}</span></div>
                <div><b><Num value={summary.data.runtimeSurface.msgInterfaces} /></b><span>{t("rtMsg")}</span></div>
              </div>
            )}
          </div>
          <div className="hero-col split">
            <NisTile />
          </div>
        </section>
      </div>

      <div className="chips" role="group" aria-label="Filters">
        <button className="chip" aria-pressed={eco === null && lic === null}
          onClick={() => setFilter(() => { setEco(null); setLic(null); })}>
          {t("fAll")}
        </button>
        {(Object.keys(ECO_LABEL) as Ecosystem[]).map((e) => (
          <button key={e} className="chip" aria-pressed={eco === e}
            onClick={() => setFilter(() => setEco(eco === e ? null : e))}>
            <i style={{ background: ECO_COLOR[e] }} />
            {e === "unknown" ? t("unknown") : ECO_LABEL[e]} · {ecoCounts[e]}
          </button>
        ))}
        <span style={{ width: 1, background: "var(--border)", margin: "2px 4px" }} />
        <button className="chip" aria-pressed={lic !== null || licOpen} aria-expanded={licOpen} onClick={() => setLicOpen(!licOpen)}>
          {t("sbLicMore")}{lic ? ` · ${lic === "copyleft" ? t("fCopyleft") : lic}` : ""} {licOpen ? "▴" : "▾"}
        </button>
        {licOpen && (
          <>
            {licenseChips.map(([name, count]) => (
              <button key={name} className="chip" aria-pressed={lic === name}
                onClick={() => setFilter(() => setLic(lic === name ? null : name))}>
                {name} · {count}
              </button>
            ))}
            {copyleftCount > 0 && (
              <button className="chip" aria-pressed={lic === "copyleft"}
                onClick={() => setFilter(() => setLic(lic === "copyleft" ? null : "copyleft"))}>
                {t("fCopyleft")} · {copyleftCount}
              </button>
            )}
          </>
        )}
      </div>

      <div className="card" style={{ padding: "0 18px 6px" }}>
        <div className="tbl-toolbar">
          <div className="tbl-search">
            <IconSearch size={13} />
            <input
              value={query}
              onChange={(e) => setFilter(() => setQuery(e.target.value))}
              placeholder={lang === "ko" ? "패키지·purl·라이선스 필터…" : "Filter by package, purl, license…"}
              aria-label="Filter table"
            />
          </div>
          <span className="tbl-count">
            {filtered.length} / {pkgs.length}
          </span>
          {pageCount > 1 && (
            <div className="pager">
              <button disabled={safePage === 0} onClick={() => setPage(safePage - 1)}>←</button>
              <span>{safePage + 1} / {pageCount}</span>
              <button disabled={safePage >= pageCount - 1} onClick={() => setPage(safePage + 1)}>→</button>
            </div>
          )}
        </div>
        <div className="tbl-wrap">
          <table className="tbl rows-click">
            <thead>
              <tr>
                {HEADERS.map((h) => (
                  <th key={h.key} className="sortable" onClick={() => toggleSort(h.key)}
                    aria-sort={sort.key === h.key ? (sort.dir === 1 ? "ascending" : "descending") : undefined}>
                    {h.label}
                    {sort.key === h.key && <span className="sort-ind">{sort.dir === 1 ? "▲" : "▼"}</span>}
                  </th>
                ))}
                <th>purl</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((p) => {
                const integ = INTEG_BADGE[p.integrity];
                return (
                  <tr
                    key={p.purl}
                    tabIndex={0}
                    onClick={() => setSelected(p)}
                    onKeyDown={(e) => { if (e.key === "Enter") setSelected(p); }}
                  >
                    <td className="pkg-name">
                      {p.name}
                      {p.vulnerable && (
                        <>{" "}<span className="badge crit plain" style={{ fontSize: 9, verticalAlign: 1 }}>CVE</span></>
                      )}
                    </td>
                    <td className="mono">{p.version}</td>
                    <td><span className={`tag ${ECO_TAG[p.ecosystem]}`}>{ECO_LABEL[p.ecosystem]}</span></td>
                    <td>{p.license}</td>
                    <td><span className={`badge ${integ.cls}`}>{integ.label}</span></td>
                    <td className="mono" style={{ color: "var(--ink-3)", maxWidth: 230, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {p.purl}
                    </td>
                  </tr>
                );
              })}
              {visible.length === 0 && (
                <tr>
                  <td colSpan={6} style={{ textAlign: "center", color: "var(--ink-3)", padding: 26 }}>
                    {lang === "ko" ? "조건에 맞는 패키지가 없습니다" : "No packages match the current filters"}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Slideover pkg={selected} onClose={() => setSelected(null)} />
    </>
  );
}
