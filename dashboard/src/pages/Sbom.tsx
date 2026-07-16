import { useState } from "react";
import { useApi } from "../api/useApi";
import { getPackages } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { Slideover } from "../components/Slideover";
import { IconDownload } from "../components/icons";
import type { Ecosystem, SbomPackage } from "../api/types";

const ECO_LABEL: Record<Ecosystem, string> = { ros: "ROS", apt: "apt", pip: "pip", unknown: "unknown" };
const ECO_TAG: Record<Ecosystem, string> = { ros: "ros", apt: "apt", pip: "pip", unknown: "unk" };
const ECO_COLOR: Record<Ecosystem, string> = {
  ros: "var(--c-ros)", apt: "var(--c-apt)", pip: "var(--c-pip)", unknown: "var(--c-unk)",
};

const INTEG_BADGE: Record<SbomPackage["integrity"], { cls: string; label: string }> = {
  verified: { cls: "ok", label: "Verified" },
  unsigned: { cls: "med", label: "Unsigned" },
  missing: { cls: "crit", label: "No Evidence" },
};

export function Sbom() {
  const { t, lang } = useI18n();
  const { data, error } = useApi(getPackages);
  const [eco, setEco] = useState<Ecosystem | null>(null);
  const [selected, setSelected] = useState<SbomPackage | null>(null);

  if (error) return <p style={{ color: "var(--crit)" }}>data load failed: {String(error)}</p>;
  const pkgs = (data ?? []).filter((p) => !eco || p.ecosystem === eco);

  return (
    <>
      <PageHead
        code="SB·02"
        title={t("sbTitle")}
        sub={
          <>
            {(data ?? []).length}{lang === "ko" ? "" : " "}{t("sbSub")}{" "}
            <span className="mono">package.xml + rosdep + colcon install/</span>
          </>
        }
        actions={<button className="btn"><IconDownload />{t("sbExport")}</button>}
      />

      <div className="chips" role="group" aria-label="Filters">
        <button className="chip" aria-pressed={eco === null} onClick={() => setEco(null)}>{t("fAll")}</button>
        {(Object.keys(ECO_LABEL) as Ecosystem[]).map((e) => (
          <button key={e} className="chip" aria-pressed={eco === e} onClick={() => setEco(eco === e ? null : e)}>
            <i style={{ background: ECO_COLOR[e] }} />
            {e === "unknown" ? t("unknown") : ECO_LABEL[e]}
          </button>
        ))}
      </div>

      <div className="card" style={{ padding: "6px 18px" }}>
        <div className="tbl-wrap">
          <table className="tbl rows-click">
            <thead>
              <tr>
                <th>{t("thPkg")}</th><th>{t("thVer")}</th><th>{t("thEco")}</th>
                <th>purl</th><th>{t("thLic")}</th><th>{t("thInteg")}</th>
              </tr>
            </thead>
            <tbody>
              {pkgs.map((p) => {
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
                    <td className="mono" style={{ color: "var(--ink-3)", maxWidth: 230, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {p.purl}
                    </td>
                    <td>{p.license}</td>
                    <td><span className={`badge ${integ.cls}`}>{integ.label}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <Slideover pkg={selected} onClose={() => setSelected(null)} />
    </>
  );
}
