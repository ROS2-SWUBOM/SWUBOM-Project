import { useWsApi } from "../api/WorkspaceContext";
import { getSummary } from "../api/client";
import { useEffect } from "react";
import { createPortal } from "react-dom";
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
  missing: { cls: "high", label: "No Evidence" },
  tampered: { cls: "crit", label: "Tampered" },
};

/* NIS-SBOM 기본항목(표 35) 컴포넌트 레벨 필드 파생 —
   문서 레벨 항목(①~⑦·⑭·⑰·⑲)은 SBOM 페이지 하단 적합성 카드가 담당 */
const aliasOf = (p: SbomPackage): string | null => {
  const tail = p.purl.split("/").pop()?.split("@")[0] ?? "";
  return tail && tail !== p.name ? tail : null;
};
const pathOf = (p: SbomPackage): string | null => {
  if (p.ecosystem === "ros") return `~/ros2_ws/install/${p.name}`;
  if (p.ecosystem === "apt") return "/opt/ros/humble (deb)";
  if (p.ecosystem === "pip") return `.venv/…/site-packages/${p.name}`;
  return null;
};
/* 컴포넌트 해시(⑫)는 무결성 검증 상태에서 파생 */
const HASH_STATE: Record<SbomPackage["integrity"], { cls: string; en: string; ko: string }> = {
  verified: { cls: "ok", en: "SHA-256 match, verified", ko: "SHA-256 일치, 검증됨" },
  unsigned: { cls: "med", en: "hash not verified", ko: "해시 미검증" },
  missing: { cls: "high", en: "no baseline to compare", ko: "비교할 baseline 없음" },
  tampered: { cls: "crit", en: "SHA-256 mismatch vs baseline — tampered", ko: "baseline 과 SHA-256 불일치 · 변조" },
};

interface Props {
  pkg: SbomPackage | null;
  onClose: () => void;
}

export function Slideover({ pkg, onClose }: Props) {
  const productName = useWsApi(getSummary).data?.scan.workspace ?? "";
  const { lang } = useI18n();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [onClose]);

  const integ = pkg ? INTEG_BADGE[pkg.integrity] : null;

  return createPortal(
    <>
      <div className={"scrim" + (pkg ? " on" : "")} onClick={onClose} />
      <div className="drawer-host">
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
              <div className="sec-lab" style={{ marginTop: 0 }}>
                {lang === "ko" ? "NIS-SBOM 기본항목 · 컴포넌트" : "NIS-SBOM basic fields · component"}
              </div>
              <dl className="kv nis-kv">
                <dt><i className="no">⑧</i>{lang === "ko" ? "이름" : "Name"}</dt>
                <dd>{pkg.name}</dd>
                <dt><i className="no">⑨</i>{lang === "ko" ? "별칭" : "Alias"}</dt>
                <dd className="mono">{aliasOf(pkg) ?? "—"}</dd>
                <dt><i className="no">⑩</i>{lang === "ko" ? "버전" : "Version"}</dt>
                <dd className="mono">{pkg.version}</dd>
                <dt><i className="no">⑪</i>{lang === "ko" ? "공급자" : "Supplier"}</dt>
                <dd>
                  <span className="badge med plain">
                    {lang === "ko" ? "미수집 · Stage 1 확장 예정" : "not collected · Stage 1 roadmap"}
                  </span>
                </dd>
                <dt><i className="no">⑫</i>{lang === "ko" ? "해시" : "Hash"}</dt>
                <dd>
                  <span className={`badge ${HASH_STATE[pkg.integrity].cls} plain`}>
                    {HASH_STATE[pkg.integrity][lang]}
                  </span>
                </dd>
                <dt><i className="no">⑬</i>{lang === "ko" ? "경로" : "Path"}</dt>
                <dd className="mono">{pathOf(pkg) ?? "—"}</dd>
                <dt><i className="no">⑮</i>{lang === "ko" ? "고유 식별자" : "Unique ID"}</dt>
                <dd className="mono">{pkg.purl}</dd>
                <dt><i className="no">⑯</i>{lang === "ko" ? "종속 관계" : "Dependency"}</dt>
                <dd>{productName} ⊃ <span className="mono">{pkg.name}</span></dd>
                <dt><i className="no">⑱</i>{lang === "ko" ? "라이선스" : "License"}</dt>
                <dd>{pkg.license}</dd>
                <dt><i className="no">⑳</i>{lang === "ko" ? "취약점" : "Vul. Info"}</dt>
                <dd>
                  {pkg.vulnerable ? (
                    <span className="badge crit plain">
                      {lang === "ko" ? "CVE 매칭, 진단 결과 참조" : "CVE matched, see Findings"}
                    </span>
                  ) : (
                    <span className="badge ok plain">{lang === "ko" ? "매칭 없음" : "none matched"}</span>
                  )}
                </dd>
              </dl>
              <p className="nis-kv-foot">
                {lang === "ko"
                  ? "문서 레벨 항목(①~⑦·⑭·⑰·⑲)은 SBOM 탐색기 하단 「NIS-SBOM 기본항목 적합성」 카드를 참고하세요."
                  : "Document-level fields (1–7, 14, 17, 19) are covered by the NIS-SBOM conformance card at the bottom of the SBOM Explorer."}
              </p>

              <div className="sec-lab">{lang === "ko" ? "수집 메타" : "Collection meta"}</div>
              <dl className="kv">
                <dt>{lang === "ko" ? "무결성" : "Integrity"}</dt>
                <dd><span className={`badge ${integ.cls}`}>{integ.label}</span></dd>
                <dt>{lang === "ko" ? "수집 출처" : "Source"}</dt><dd>{SRC[pkg.ecosystem][lang]}</dd>
              </dl>

              {pkg.vulnerable && (
                <>
                  <div className="sec-lab">{lang === "ko" ? "미해결 진단" : "Open findings"}</div>
                  <div className="link-item" style={{ borderColor: "color-mix(in srgb,var(--crit) 40%,transparent)" }}>
                    <span className="badge crit">CVE</span>
                    <Link className="mono" to="/findings" onClick={onClose} style={{ color: "var(--accent-ink)" }}>
                      {lang === "ko" ? "진단 결과에서 상세 확인 →" : "See details in Findings →"}
                    </Link>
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
      </div>
    </>,
    document.body,
  );
}
