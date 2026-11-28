import { useEffect, useRef, useState } from "react";
import { useApi } from "../../api/useApi";
import { useWsApi } from "../../api/WorkspaceContext";
import { getSummary, getWorkspaces } from "../../api/client";
import { useI18n } from "../../i18n/I18nContext";
import { useTheme } from "../../theme/ThemeContext";
import { IconBell, IconChevronDown, IconMoon, IconSearch } from "../icons";
import { buildTicks } from "../Ticker";
import type { Summary, WorkspaceSummary } from "../../api/types";
import { WorkspaceDrawer } from "../WorkspaceDrawer";
import { useWorkspace } from "../../api/WorkspaceContext";

function NotifBell({ summary }: { summary: Summary | null }) {
  const { lang } = useI18n();
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="notif-wrap" ref={wrapRef}>
      <button className="icon-btn" aria-label="Notifications" aria-expanded={open} onClick={() => setOpen(!open)}>
        <IconBell />
        <span className="ping" />
      </button>
      {open && summary && (
        <div className="notif-pop" role="dialog" aria-label="Scan activity">
          <div className="notif-head">
            {lang === "ko" ? `스캔 활동 · #${summary.scan.scanId}` : `Scan activity · #${summary.scan.scanId}`}
          </div>
          {buildTicks(summary, lang).map((html, i) => (
            <div className="notif-item" key={i} dangerouslySetInnerHTML={{ __html: html }} />
          ))}
        </div>
      )}
    </div>
  );
}

interface Props {
  onSearchOpen: () => void;
}

function WsSelect() {
  const { lang } = useI18n();
  const { data } = useWsApi(getSummary);
  const { ws, setWs, fleet: fleetRows } = useWorkspace();
  const fleet = useApi(getWorkspaces);
  const [open, setOpen] = useState(false);
  const [sel, setSel] = useState<WorkspaceSummary | null>(null);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const current = fleetRows.find((w) => w.id === ws)?.name ?? data?.scan.workspace ?? "…";

  return (
    <div className="ws-wrap" ref={wrapRef}>
      <button className="ws-select" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="ws-dot" />
        {current}
        <span className="chev"><IconChevronDown size={11} /></span>
      </button>
      {open && (
        <div className="ws-pop" role="dialog" aria-label="Workspaces">
          <div className="ws-pop-head">
            {lang === "ko" ? "분석된 워크스페이스" : "Analyzed workspaces"}
            <span>{fleet.data?.length ?? 0}</span>
          </div>
          {(fleet.data ?? []).map((w) => {
            const active = w.id === ws;
            const selectable = w.hasDetail !== false;
            return (
              <button
                className={"ws-row" + (active ? " active" : "")}
                key={w.id}
                title={selectable ? undefined : (lang === "ko" ? "요약만 있음 — 상세 데이터 미생성" : "Summary only — no detail export")}
                onClick={() => { setOpen(false); if (selectable) setWs(w.id); else setSel(w); }}
              >
                <span className="ws-dot" style={active ? undefined : { background: "var(--ink-3)", boxShadow: "none" }} />
                <div className="ws-row-main">
                  <b>{w.name}</b>
                  <span className="mono">{w.id} · {w.exportedAt?.slice(0, 10)}</span>
                </div>
                <div className="ws-row-stats">
                  <span><b>{w.packages}</b>{lang === "ko" ? "패키지" : "pkgs"}</span>
                  <span><b>{w.findings}</b>{lang === "ko" ? "진단" : "findings"}</span>
                  {w.nisScore != null && <span><b>{w.nisScore}%</b>NIS</span>}
                </div>
                <span
                  className="chev ws-info"
                  role="button"
                  tabIndex={0}
                  aria-label="details"
                  onClick={(e) => { e.stopPropagation(); setOpen(false); setSel(w); }}
                  onKeyDown={(e) => { if (e.key === "Enter") { e.stopPropagation(); setOpen(false); setSel(w); } }}
                >ⓘ</span>
              </button>
            );
          })}
          <div className="ws-pop-foot">
            {lang === "ko"
              ? "행을 누르면 모든 화면이 해당 워크스페이스로 전환됩니다 · ⓘ 실측 요약"
              : "Select a row to switch every page to that workspace · ⓘ measured summary"}
          </div>
        </div>
      )}
      <WorkspaceDrawer ws={sel} onClose={() => setSel(null)} />
    </div>
  );
}

export function Topbar({ onSearchOpen }: Props) {
  const { lang, setLang, t } = useI18n();
  const { toggle } = useTheme();
  const { data } = useWsApi(getSummary);

  return (
    <header className="topbar">
      <WsSelect />
      {data && <span className="live-chip" title={t("scanChipTip")}><span>SCAN #{data.scan.scanId}</span></span>}
      <button className="search" onClick={onSearchOpen} aria-label="Search (⌘K)">
        <IconSearch />
        <span style={{ flex: 1, textAlign: "left", fontSize: 13.5 }}>{t("searchPh")}</span>
        <kbd>⌘K</kbd>
      </button>
      <div className="top-actions">
        <div className="lang-seg" role="group" aria-label="Language">
          <button aria-pressed={lang === "ko"} onClick={() => setLang("ko")}>한국어</button>
          <button aria-pressed={lang === "en"} onClick={() => setLang("en")}>EN</button>
        </div>
        <NotifBell summary={data} />
        <button className="icon-btn" aria-label="Toggle theme" onClick={toggle}>
          <IconMoon />
        </button>
      </div>
    </header>
  );
}
