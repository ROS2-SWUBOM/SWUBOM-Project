import { NavLink } from "react-router-dom";
import { useWorkspace, useWsApi } from "../../api/WorkspaceContext";
import { getSummary } from "../../api/client";
import { useI18n } from "../../i18n/I18nContext";
import type { DictKey } from "../../i18n/dict";
import type { Summary } from "../../api/types";
import {
  IconChat, IconCube, IconDoc, IconGauge, IconGear, IconGraph, IconGrid, IconWarn,
} from "../icons";
import type { ReactNode } from "react";
import { sctsGrade } from "../../utils/sctsGrade";
import { formatKstDate } from "../../utils/time";

interface NavEntry {
  to: string;
  labelKey: DictKey;
  icon: ReactNode;
  badge?: number;
}

const OPERATE: NavEntry[] = [
  { to: "/reports", labelKey: "mReports", icon: <IconDoc /> },
  { to: "/assistant", labelKey: "mAssistant", icon: <IconChat /> },
  { to: "/settings", labelKey: "mSettings", icon: <IconGear /> },
];

function ChainMini({ data }: { data: Summary | null }) {
  const { t, lang } = useI18n();
  /* 등록된 핵심 제어 인터페이스 수 (설정·SCTS 화면과 같은 값). 예전에는 도달 판정 구성요소 수를 세고 있었다 */
  const reachTotal = data ? data.reachability.interfaces.length : null;
  const surf = data && data.runtimeSurfaceMeasured !== false ? data.runtimeSurface : null;
  const rows: { labelKey: DictKey; count: number | null; color: string }[] = [
    { labelKey: "lgComp", count: data?.kpi.components ?? null, color: "var(--c-apt)" },
    { labelKey: "lgExe", count: surf?.executables ?? null, color: "var(--c-ros)" },
    { labelKey: "rtLaunch", count: surf?.launchFiles ?? null, color: "var(--accent)" },
    { labelKey: "lgCrit", count: reachTotal, color: "var(--crit)" },
  ];
  return (
    <div className="chain-mini">
      <div className="cm-title">{lang === "ko" ? "공급망 계층" : "Supply chain layers"}</div>
      <div className="cm-rows">
        {rows.map((r) => (
          <div className="cm-row" key={r.labelKey}>
            <i style={{ background: r.color }} />
            {t(r.labelKey)}
            <b>{r.count ?? "—"}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

function NavItem({ entry }: { entry: NavEntry }) {
  const { t } = useI18n();
  return (
    <NavLink to={entry.to} end={entry.to === "/"} className={({ isActive }) => "nav-item" + (isActive ? " active" : "")}>
      {entry.icon}
      <span>{t(entry.labelKey)}</span>
      {entry.badge != null && entry.badge > 0 && <em className="nav-badge">{entry.badge}</em>}
    </NavLink>
  );
}

export function Sidebar() {
  const { t } = useI18n();
  const { data } = useWsApi(getSummary);
  const { ws } = useWorkspace();

  const analyze: NavEntry[] = [
    { to: "/", labelKey: "mOverview", icon: <IconGrid /> },
    { to: "/sbom", labelKey: "mSbom", icon: <IconCube /> },
    { to: "/findings", labelKey: "mFindings", icon: <IconWarn />, badge: data?.kpi.criticalFindings },
    { to: "/impact", labelKey: "mImpact", icon: <IconGraph /> },
    { to: "/scts", labelKey: "mScts", icon: <IconGauge /> },
  ];

  /* pending 이면 숫자 자리 채움(0)을 쓰지 않는다 */
  const pending = data?.trust.status === "pending";
  const scts = pending ? null : data?.trust.scts ?? null;

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">
          <img src="/logo3.png" alt="SWUBOM logo" />
        </div>
        <div className="brand-name">SWUBOM</div>
      </div>
      <nav className="nav" aria-label="Primary">
        <div className="nav-label">{t("navAnalyze")}</div>
        {analyze.map((e) => <NavItem key={e.to} entry={e} />)}
        <div className="nav-label">{t("navOperate")}</div>
        {OPERATE.map((e) => <NavItem key={e.to} entry={e} />)}
      </nav>
      <ChainMini data={data} />
      <div className="side-foot">
        <div className="side-score">
          <div className="side-score-lab">{`${t("sideScore")} · ${ws.toUpperCase()}`}</div>
          <div className="side-score-num">
            {scts != null ? scts.toFixed(2) : "—"} <small>/ 1.00 · {scts != null ? sctsGrade(scts).label : pending ? t("scPending") : "—"}</small>
          </div>
          <div className="side-meter"><i style={{ width: `${(scts ?? 0) * 100}%`, background: scts != null ? sctsGrade(scts).color : undefined }} /></div>
        </div>
        {data && (
          <div className="side-scan">
            <span>SCAN #{data.scan.scanId}</span>
            <span>{formatKstDate(data.scan.scannedAt)}</span>
          </div>
        )}
      </div>
    </aside>
  );
}
