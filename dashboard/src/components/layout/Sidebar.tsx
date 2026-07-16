import { NavLink } from "react-router-dom";
import { useI18n } from "../../i18n/I18nContext";
import type { DictKey } from "../../i18n/dict";
import {
  IconChat, IconChevronDown, IconCube, IconDoc, IconGauge, IconGear, IconGraph, IconGrid, IconWarn,
} from "../icons";
import type { ReactNode } from "react";

interface NavEntry {
  to: string;
  labelKey: DictKey;
  icon: ReactNode;
  badge?: number;
}

const ANALYZE: NavEntry[] = [
  { to: "/", labelKey: "mOverview", icon: <IconGrid /> },
  { to: "/sbom", labelKey: "mSbom", icon: <IconCube /> },
  { to: "/findings", labelKey: "mFindings", icon: <IconWarn />, badge: 12 },
  { to: "/impact", labelKey: "mImpact", icon: <IconGraph /> },
  { to: "/scts", labelKey: "mScts", icon: <IconGauge /> },
];

const OPERATE: NavEntry[] = [
  { to: "/reports", labelKey: "mReports", icon: <IconDoc /> },
  { to: "/assistant", labelKey: "mAssistant", icon: <IconChat /> },
  { to: "/settings", labelKey: "mSettings", icon: <IconGear /> },
];

const CHAIN_ROWS: { labelKey: DictKey; count: number; color: string }[] = [
  { labelKey: "lgComp", count: 486, color: "var(--c-apt)" },
  { labelKey: "lgExe", count: 87, color: "var(--c-ros)" },
  { labelKey: "lgNode", count: 41, color: "var(--accent)" },
  { labelKey: "lgTopic", count: 156, color: "var(--c-pip)" },
  { labelKey: "lgCrit", count: 8, color: "var(--crit)" },
];

function ChainMini() {
  const { t, lang } = useI18n();
  return (
    <div className="chain-mini">
      <div className="cm-title">{lang === "ko" ? "공급망 계층" : "Supply chain layers"}</div>
      <div className="cm-rows">
        {CHAIN_ROWS.map((r) => (
          <div className="cm-row" key={r.labelKey}>
            <i style={{ background: r.color }} />
            {t(r.labelKey)}
            <b>{r.count}</b>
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
      {entry.badge != null && <em className="nav-badge">{entry.badge}</em>}
    </NavLink>
  );
}

export function Sidebar() {
  const { t } = useI18n();
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark"><IconCube /></div>
        <div className="brand-name">SWUBOM</div>
      </div>
      <nav className="nav" aria-label="Primary">
        <div className="nav-label">{t("navAnalyze")}</div>
        {ANALYZE.map((e) => <NavItem key={e.to} entry={e} />)}
        <div className="nav-label">{t("navOperate")}</div>
        {OPERATE.map((e) => <NavItem key={e.to} entry={e} />)}
      </nav>
      <ChainMini />
      <div className="side-foot">
        <div className="side-score">
          <div className="side-score-lab">{t("sideScore")}</div>
          <div className="side-score-num">0.71 <small>{t("sideGood")}</small></div>
          <div className="side-meter"><i /></div>
        </div>
        <div className="side-user">
          <span className="avatar">SY</span>
          <div className="grow"><b>seyeon</b><span>Administrator</span></div>
          <span className="chev"><IconChevronDown /></span>
        </div>
      </div>
    </aside>
  );
}
