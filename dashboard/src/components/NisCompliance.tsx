import { useState } from "react";
import { useI18n } from "../i18n/I18nContext";
import { Drawer } from "./Drawer";
import { Tap } from "./Tap";
import { Num } from "./Num";
import type { LocalizedText } from "../api/types";

/* 국가정보원 『SW 공급망 보안 가이드라인』(2024.05) 표 35 — NIS-SBOM 기본항목 v1.0.
   20개 항목 각각에 대해 SWUBOM 파이프라인 산출물의 커버리지를 표시한다. */

type NisStatus = "ok" | "part" | "na";

interface NisItem {
  n: number;
  field: string; // official field name (English, per Table 35)
  how: LocalizedText; // how SWUBOM covers it
  status: NisStatus;
}

const ITEMS: NisItem[] = [
  { n: 1, field: "SBOM Standard", status: "ok", how: { ko: "CycloneDX 1.5", en: "CycloneDX 1.5" } },
  { n: 2, field: "SBOM Type", status: "ok", how: { ko: "Analyzed · colcon build 후 분석", en: "Analyzed · post colcon build" } },
  { n: 3, field: "CycloneDX No.", status: "ok", how: { ko: "serialNumber 필드", en: "serialNumber field" } },
  { n: 4, field: "SPDX Doc. ID", status: "na", how: { ko: "CycloneDX 채택으로 해당없음", en: "N/A, CycloneDX adopted" } },
  { n: 5, field: "SBOM ID", status: "ok", how: { ko: "스캔 ID + serialNumber", en: "scan ID + serialNumber" } },
  { n: 6, field: "Product Name", status: "ok", how: { ko: "Nav2 Navigation Stack", en: "Nav2 Navigation Stack" } },
  { n: 7, field: "Product Version", status: "ok", how: { ko: "ROS 2 Humble", en: "ROS 2 Humble" } },
  { n: 8, field: "Component Name", status: "ok", how: { ko: "package.xml + colcon install/", en: "package.xml + colcon install/" } },
  { n: 9, field: "Component Alias", status: "ok", how: { ko: "rosdep 키 ↔ apt/pip 매핑", en: "rosdep key ↔ apt/pip mapping" } },
  { n: 10, field: "Component Version", status: "ok", how: { ko: "생태계별 버전 수집", en: "per-ecosystem version" } },
  { n: 11, field: "Component Supplier", status: "part", how: { ko: "ROS Index maintainer 일부만 확보", en: "partial: ROS Index maintainers" } },
  { n: 12, field: "Component Hash", status: "part", how: { ko: "apt/pip SHA-256 · 소스빌드 미포함", en: "apt/pip SHA-256 · source builds pending" } },
  { n: 13, field: "Component Path", status: "ok", how: { ko: "install/ 실제 경로 검증", en: "verified install/ path" } },
  { n: 14, field: "SBOM Author", status: "ok", how: { ko: "SWUBOM pipeline v1.4", en: "SWUBOM pipeline v1.4" } },
  { n: 15, field: "Unique Identifier", status: "ok", how: { ko: "purl (pkg:ros/apt/pypi)", en: "purl (pkg:ros/apt/pypi)" } },
  { n: 16, field: "Dependency Relationship", status: "ok", how: { ko: "build/exec/test 의존 그래프", en: "build/exec/test dependency graph" } },
  { n: 17, field: "Timestamp", status: "ok", how: { ko: "스캔 시각 기록", en: "scan timestamp" } },
  { n: 18, field: "License Name·Version", status: "part", how: { ko: "일부 vendor 패키지 라이선스 미상", en: "partial: some vendor licenses unknown" } },
  { n: 19, field: "Vul. DB", status: "ok", how: { ko: "NVD(CVE) · OSV 연동", en: "NVD (CVE) · OSV linked" } },
  { n: 20, field: "Vul. Info", status: "ok", how: { ko: "CVE ID + CVSS 등급 연동", en: "CVE ID + CVSS score" } },
];

const STATUS_BADGE: Record<NisStatus, { cls: string; labelKey: "nisOk" | "nisPart" | "nisNa" }> = {
  ok: { cls: "ok", labelKey: "nisOk" },
  part: { cls: "med", labelKey: "nisPart" },
  na: { cls: "neutral", labelKey: "nisNa" },
};

const countStatus = () => ITEMS.reduce(
  (acc, it) => { acc[it.status]++; return acc; },
  { ok: 0, part: 0, na: 0 } as Record<NisStatus, number>,
);

/* Hero tile — big met/total number; click opens the 20-row table in a drawer (L1). */
export function NisTile() {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const counts = countStatus();
  const applicable = ITEMS.length - counts.na;
  return (
    <>
      <Tap className="nis-tile" onClick={() => setOpen(true)} hint={lang === "ko" ? "20항목 보기" : "all 20 fields"} label={t("nisT")}>
        <div className="hero-lab">{t("sbNisTile")}</div>
        <div className="hero-num">
          <Num value={counts.ok} /><small>/ {applicable} {t("sbNisMet")}</small>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <span className="badge ok">{t("nisOk")} {counts.ok}</span>
          <span className="badge med">{t("nisPart")} {counts.part}</span>
          <span className="badge neutral plain">{t("nisNa")} {counts.na}</span>
        </div>
        <p className="hero-note" style={{ fontSize: 11.5, color: "var(--ink-3)" }}>{t("nisH")}</p>
      </Tap>
      <Drawer open={open} onClose={() => setOpen(false)} eyebrow="NIS-SBOM v1.0 · Table 35" title={t("nisT")} width={520}>
        <NisBody />
      </Drawer>
    </>
  );
}

export function NisBody() {
  const { t, lang } = useI18n();
  return (
    <>
      <div className="nis-grid" style={{ gridTemplateColumns: "1fr" }}>
        {ITEMS.map((it) => {
          const b = STATUS_BADGE[it.status];
          return (
            <div className="nis-row" key={it.n}>
              <span className="n">{it.n}</span>
              <span className="f">{it.field}</span>
              <span className="d" title={it.how[lang]}>{it.how[lang]}</span>
              <span className={`badge plain ${b.cls}`}>{t(b.labelKey)}</span>
            </div>
          );
        })}
      </div>
      <p className="nis-foot">
        {lang === "ko"
          ? "부분 충족 항목(공급자·해시·라이선스)은 소스 빌드 패키지의 출처 증빙이 등록되면 충족으로 전환됩니다."
          : "Partial items (supplier, hash, license) become fully met once provenance is registered for source-built packages."}
      </p>
    </>
  );
}

export function NisCompliance() {
  const { t, lang } = useI18n();
  const counts = ITEMS.reduce(
    (acc, it) => { acc[it.status]++; return acc; },
    { ok: 0, part: 0, na: 0 } as Record<NisStatus, number>,
  );

  return (
    <div className="card span-12">
      <div className="card-head">
        <h2>{t("nisT")}</h2>
        <span className="hint">{t("nisH")}</span>
      </div>
      <div className="nis-sum">
        <span className="badge ok">{t("nisOk")} {counts.ok} / {ITEMS.length}</span>
        <span className="badge med">{t("nisPart")} {counts.part}</span>
        <span className="badge neutral plain">{t("nisNa")} {counts.na}</span>
      </div>
      <div className="nis-grid">
        {ITEMS.map((it) => {
          const b = STATUS_BADGE[it.status];
          return (
            <div className="nis-row" key={it.n}>
              <span className="n">{it.n}</span>
              <span className="f">{it.field}</span>
              <span className="d" title={it.how[lang]}>{it.how[lang]}</span>
              <span className={`badge plain ${b.cls}`}>{t(b.labelKey)}</span>
            </div>
          );
        })}
      </div>
      <p className="nis-foot">
        {lang === "ko"
          ? "부분 충족 항목(공급자·해시·라이선스)은 소스 빌드 패키지의 출처 증빙이 등록되면 충족으로 전환됩니다."
          : "Partial items (supplier, hash, license) become fully met once provenance is registered for source-built packages."}
      </p>
    </div>
  );
}
