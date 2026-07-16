import { useEffect, useRef, useState } from "react";
import { useI18n } from "../../i18n/I18nContext";
import { useTheme } from "../../theme/ThemeContext";
import { IconBell, IconChevronDown, IconMoon, IconSearch } from "../icons";
import { TICKS } from "../Ticker";

function NotifBell() {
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
      {open && (
        <div className="notif-pop" role="dialog" aria-label="Scan activity">
          <div className="notif-head">{lang === "ko" ? "스캔 활동 · #52" : "Scan activity · #52"}</div>
          {TICKS[lang].map((html, i) => (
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

export function Topbar({ onSearchOpen }: Props) {
  const { lang, setLang, t } = useI18n();
  const { toggle } = useTheme();

  return (
    <header className="topbar">
      <button className="ws-select">
        <span className="ws-dot" />
        Nav2 Navigation Stack
        <span className="chev"><IconChevronDown size={11} /></span>
      </button>
      <span className="live-chip"><i /><span>{t("liveChip")}</span></span>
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
        <NotifBell />
        <button className="icon-btn" aria-label="Toggle theme" onClick={toggle}>
          <IconMoon />
        </button>
        <button className="avatar" aria-label="Account">SY</button>
      </div>
    </header>
  );
}
