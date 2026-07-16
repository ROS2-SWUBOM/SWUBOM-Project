import { useEffect } from "react";
import { Link } from "react-router-dom";
import { useI18n } from "../i18n/I18nContext";
import type { Ecosystem, SbomPackage } from "../api/types";

const ECO_LABEL: Record<Ecosystem, string> = { ros: "ROS", apt: "apt", pip: "pip", unknown: "unknown" };
const ECO_TAG: Record<Ecosystem, string> = { ros: "ros", apt: "apt", pip: "pip", unknown: "unk" };

const SRC: Record<Ecosystem, { en: string; ko: string }> = {
  ros: { en: "package.xml + colcon install/", ko: "package.xml + colcon install/ 스캔" },
  apt: { en: "rosdep → dpkg", ko: "rosdep → dpkg 매핑" },
  pip: { en: "rosdep → pip freeze", ko: "rosdep → pip freeze 매핑" },
  unknown: { en: "install/ scan (unattributed)", ko: "install/ 스캔 (미귀속)" },
};

const INTEG_BADGE: Record<SbomPackage["integrity"], { cls: string; label: string }> = {
  verified: { cls: "ok", label: "Verified" },
  unsigned: { cls: "med", label: "Unsigned" },
  missing: { cls: "crit", label: "No Evidence" },
};

interface Props {
  pkg: SbomPackage | null;
  onClose: () => void;
}

export function Slideover({ pkg, onClose }: Props) {
  const { lang } = useI18n();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [onClose]);

  const integ = pkg ? INTEG_BADGE[pkg.integrity] : null;

  return (
    <>
      <div className={"scrim" + (pkg ? " on" : "")} onClick={onClose} />
      <aside className={"slideover" + (pkg ? " open" : "")} aria-label="Package details">
        {pkg && integ && (
          <>
            <div className="slideover-head">
              <span className={`tag ${ECO_TAG[pkg.ecosystem]}`}>{ECO_LABEL[pkg.ecosystem]}</span>
              <h3>{pkg.name} <span className="mono" style={{ color: "var(--ink-3)" }}>{pkg.version}</span></h3>
              <button className="icon-btn" style={{ marginLeft: "auto" }} onClick={onClose} aria-label="Close panel">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
                  <path d="M18 6L6 18M6 6l12 12" />
                </svg>
              </button>
            </div>
            <div className="slideover-body">
              <dl className="kv">
                <dt>purl</dt><dd className="mono">{pkg.purl}</dd>
                <dt>bom-ref</dt><dd className="mono">urn:swubom:{pkg.ecosystem}:{pkg.name}@{pkg.version}</dd>
                <dt>{lang === "ko" ? "라이선스" : "License"}</dt><dd>{pkg.license}</dd>
                <dt>{lang === "ko" ? "무결성" : "Integrity"}</dt>
                <dd><span className={`badge ${integ.cls}`}>{integ.label}</span></dd>
                <dt>{lang === "ko" ? "최초 확인" : "First seen"}</dt><dd>baseline-47 · 2026-06-02</dd>
                <dt>{lang === "ko" ? "수집 출처" : "Source"}</dt><dd>{SRC[pkg.ecosystem][lang]}</dd>
              </dl>

              {pkg.vulnerable && (
                <>
                  <div className="sec-lab">{lang === "ko" ? "미해결 진단" : "Open findings"}</div>
                  <div className="link-item" style={{ borderColor: "color-mix(in srgb,var(--crit) 40%,transparent)" }}>
                    <span className="badge crit">Critical</span>
                    <span className="mono">{pkg.name === "PyYAML" ? "CVE-2020-14343" : "CVE-2021-34141"}</span>
                    <span style={{ marginLeft: "auto", color: "var(--ink-3)", fontSize: 11 }}>
                      {lang === "ko" ? "도달 가능" : "reachable"}
                    </span>
                  </div>
                </>
              )}

              <div className="sec-lab">{lang === "ko" ? "연결된 런타임 아티팩트" : "Linked runtime artifacts"}</div>
              <div className="link-list">
                {pkg.links.map((l) => (
                  <div className="link-item" key={l}>
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--ink-3)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M10 13a5 5 0 007.5.5l3-3a5 5 0 00-7-7l-1.7 1.7" />
                      <path d="M14 11a5 5 0 00-7.5-.5l-3 3a5 5 0 007 7l1.7-1.7" />
                    </svg>
                    <span className="mono">{l}</span>
                  </div>
                ))}
              </div>

              <div className="sec-lab">{lang === "ko" ? "바로가기" : "Actions"}</div>
              <div style={{ display: "flex", gap: 8 }}>
                <Link className="btn" style={{ flex: 1 }} to="/impact" onClick={onClose}>
                  {lang === "ko" ? "영향 그래프" : "Impact graph"}
                </Link>
                <Link className="btn" style={{ flex: 1 }} to="/findings" onClick={onClose}>
                  {lang === "ko" ? "진단 결과" : "Findings"}
                </Link>
              </div>
            </div>
          </>
        )}
      </aside>
    </>
  );
}
