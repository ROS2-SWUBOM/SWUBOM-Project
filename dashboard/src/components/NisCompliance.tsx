import { useState } from "react";
import { Link } from "react-router-dom";
import { getNis } from "../api/client";
import type { LocalizedText, NisReportItem, NisStatus } from "../api/types";
import { useI18n } from "../i18n/I18nContext";
import { useWsApi } from "../api/WorkspaceContext";
import { Drawer } from "./Drawer";
import { Tap } from "./Tap";
import { Num } from "./Num";
import { IconDownload, IconShield } from "./icons";

/* 국가정보원 『SW 공급망 보안 가이드라인』(2024.05) 표 35, NIS-SBOM 기본항목 v1.0.
   백엔드 적합성 리포트(public/data/nis.json, nis_validator.py 산출)를 소비해
   20개 항목의 실측 충족 상태를 표시한다. 리포트가 없으면 설계 기준 표로 폴백. */

interface StaticItem {
  n: number;
  field: string; // official field name (English, per Table 35)
  how: LocalizedText; // how SWUBOM covers it
  status: NisStatus;
}

/* 항목별 SWUBOM 커버 방식 설명 (실측 detail 옆에 함께 표시) + 폴백용 설계 기준 */
const ITEMS: StaticItem[] = [
  { n: 1, field: "SBOM Standard", status: "ok", how: { ko: "NIS-SBOM 1.0 / CycloneDX 1.6", en: "NIS-SBOM 1.0 / CycloneDX 1.6" } },
  { n: 2, field: "SBOM Type", status: "ok", how: { ko: "Analyzed · colcon build 후 분석", en: "Analyzed · post colcon build" } },
  { n: 3, field: "CycloneDX No.", status: "ok", how: { ko: "serialNumber (urn:uuid)", en: "serialNumber (urn:uuid)" } },
  { n: 4, field: "SPDX Doc. ID", status: "na", how: { ko: "CycloneDX 채택으로 해당없음", en: "N/A, CycloneDX adopted" } },
  { n: 5, field: "SBOM ID", status: "ok", how: { ko: "기업명-생성일-일련번호 6자리", en: "org-date-serial(6) document ID" } },
  { n: 6, field: "Product Name", status: "ok", how: { ko: "metadata.component.name (워크스페이스 제품명)", en: "metadata.component.name" } },
  { n: 7, field: "Product Version", status: "ok", how: { ko: "ROS 2 Humble", en: "ROS 2 Humble" } },
  { n: 8, field: "Component Name", status: "ok", how: { ko: "package.xml + colcon install/", en: "package.xml + colcon install/" } },
  { n: 9, field: "Component Alias", status: "ok", how: { ko: "ros-humble-* apt 별칭", en: "ros-humble-* apt alias" } },
  { n: 10, field: "Component Version", status: "ok", how: { ko: "package.xml <version> 백필", en: "backfilled from package.xml <version>" } },
  { n: 11, field: "Component Supplier", status: "ok", how: { ko: "package.xml maintainer", en: "package.xml maintainer" } },
  { n: 12, field: "Component Hash", status: "ok", how: { ko: "파일 해시 매니페스트 SHA-256", en: "SHA-256 file-hash manifest" } },
  { n: 13, field: "Component Path", status: "part", how: { ko: "install/ 실제 경로 검증", en: "verified install/ path" } },
  { n: 14, field: "SBOM Author", status: "ok", how: { ko: "SWUBOM pipeline", en: "SWUBOM pipeline" } },
  { n: 15, field: "Unique Identifier", status: "ok", how: { ko: "purl (pkg:deb/pypi)", en: "purl (pkg:deb/pypi)" } },
  { n: 16, field: "Dependency Relationship", status: "ok", how: { ko: "CycloneDX dependencies 그래프", en: "CycloneDX dependencies graph" } },
  { n: 17, field: "Timestamp", status: "ok", how: { ko: "metadata.timestamp (UTC)", en: "metadata.timestamp (UTC)" } },
  { n: 18, field: "License Name·Version", status: "ok", how: { ko: "package.xml <license> 백필", en: "backfilled from package.xml <license>" } },
  { n: 19, field: "Vul. DB", status: "ok", how: { ko: "NVD(CVE) · OSV 연동", en: "NVD (CVE) · OSV linked" } },
  { n: 20, field: "Vul. Info", status: "ok", how: { ko: "CVE ID + CVSS 등급 연동", en: "CVE ID + CVSS score" } },
];

const HOW_BY_N = new Map(ITEMS.map((item) => [item.n, item.how]));

const STATUS_BADGE: Record<NisStatus, { cls: string; labelKey: "nisOk" | "nisPart" | "nisNa" | "nisMiss" }> = {
  ok: { cls: "ok", labelKey: "nisOk" },
  part: { cls: "med", labelKey: "nisPart" },
  miss: { cls: "crit", labelKey: "nisMiss" },
  na: { cls: "neutral", labelKey: "nisNa" },
};

interface Row {
  n: number;
  field: string;
  status: NisStatus;
  text: string;
  title: string;
}

/* 실측 리포트가 있으면 그 값으로, 없으면 설계 기준으로 행·집계를 만든다 */
function useNisRows() {
  const { lang } = useI18n();
  const { data, loading } = useWsApi(getNis);
  const measured = data !== null;

  const rows: Row[] = measured
    ? data.items.map((item: NisReportItem) => {
        const how = HOW_BY_N.get(item.n);
        const text = item.status === "na" || !item.detail ? (how?.[lang] ?? "") : item.detail;
        return {
          n: item.n,
          field: item.field,
          status: item.status,
          text,
          title: how ? `${how[lang]} · ${item.detail} (${item.coverage_pct}%)` : item.detail,
        };
      })
    : ITEMS.map((item) => ({
        n: item.n,
        field: item.field,
        status: item.status,
        text: item.how[lang],
        title: item.how[lang],
      }));

  const counts = rows.reduce(
    (acc, row) => { acc[row.status]++; return acc; },
    { ok: 0, part: 0, miss: 0, na: 0 } as Record<NisStatus, number>,
  );
  return { rows, counts, measured, data, loading };
}

/* Hero tile — big met/total number; click opens the 20-row table in a drawer (L1). */
export function NisTile() {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const { counts, measured, data, loading } = useNisRows();
  const applicable = 20 - counts.na;

  /* 이 워크스페이스에 실측 리포트(nis.json)가 없으면 설계 기준값으로 채우지 않는다 —
     "충족"·"규제 충족 SBOM" 배지가 실측처럼 보이기 때문 (SCTS 미산출과 같은 규칙) */
  if (!measured && !loading) {
    return (
      <div className="nis-tile">
        <div className="hero-lab">{t("sbNisTile")}</div>
        <div className="scts-pending nis-pending" role="note">
          <b>{t("nisPendingV")}</b>
          <span>{t("nisPendingBody")}</span>
        </div>
      </div>
    );
  }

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
          {counts.miss > 0 && <span className="badge crit">{t("nisMiss")} {counts.miss}</span>}
          <span className="badge neutral plain">{t("nisNa")} {counts.na}</span>
          {measured && data && (
            <span className="badge neutral plain">{t("nisScore")} {data.summary.score_pct}%</span>
          )}
        </div>
        <p className="hero-note" style={{ fontSize: 11.5, color: "var(--ink-3)" }}>{t("nisH")}</p>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginTop: 4 }}>
          {counts.miss === 0 && (
            <span className="badge ok" title={lang === "ko" ? "국가정보원 『SW 공급망 보안 가이드라인』 표 35 기준 미충족 항목 없음" : "No missing fields against the NIS Table 35 baseline"}>
              <IconShield size={10} />{t("nisRegBadge")}
            </span>
          )}
          <Link className="btn" to="/reports" style={{ padding: "6px 12px", fontSize: 11.5 }} onClick={(e) => e.stopPropagation()}>
            <IconDownload size={12} />{t("nisRegBtn")}
          </Link>
        </div>
      </Tap>
      <Drawer open={open} onClose={() => setOpen(false)} eyebrow="NIS-SBOM v1.0 · Table 35" title={t("nisT")} width={520}>
        <NisBody />
      </Drawer>
    </>
  );
}

export function NisBody() {
  const { t, lang } = useI18n();
  const { rows, measured, data } = useNisRows();

  return (
    <>
      <div className="nis-grid" style={{ gridTemplateColumns: "1fr" }}>
        {rows.map((row) => {
          const badge = STATUS_BADGE[row.status];
          return (
            <div className="nis-row" key={row.n}>
              <span className="n">{row.n}</span>
              <span className="f">{row.field}</span>
              <span className="d" title={row.title}>{row.text}</span>
              <span className={`badge plain ${badge.cls}`}>{t(badge.labelKey)}</span>
            </div>
          );
        })}
      </div>
      <p className="nis-foot">
        {measured && data
          ? (lang === "ko"
              ? `실측 기준: ${data.component_count}개 컴포넌트, ${new Date(data.generated_at).toLocaleString("ko-KR")} 생성 (nis_compliance_report.json)`
              : `Measured: ${data.component_count} components, generated ${new Date(data.generated_at).toLocaleString("en-US")} (nis_compliance_report.json)`)
          : t("nisStatic")}
      </p>
    </>
  );
}

/* 전체 폭 카드 버전 (필요 시 페이지에 직접 배치) */
export function NisCompliance() {
  const { t } = useI18n();
  const { counts, measured, data } = useNisRows();

  return (
    <div className="card span-12">
      <div className="card-head">
        <h2>{t("nisT")}</h2>
        <span className="hint">{t("nisH")}</span>
      </div>
      <div className="nis-sum">
        <span className="badge ok">{t("nisOk")} {counts.ok} / 20</span>
        <span className="badge med">{t("nisPart")} {counts.part}</span>
        {counts.miss > 0 && <span className="badge crit">{t("nisMiss")} {counts.miss}</span>}
        <span className="badge neutral plain">{t("nisNa")} {counts.na}</span>
        {measured && data && (
          <span className="badge neutral plain">{t("nisScore")} {data.summary.score_pct}%</span>
        )}
      </div>
      <NisBody />
    </div>
  );
}
