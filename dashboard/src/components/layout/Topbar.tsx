import { useI18n } from "../../i18n/I18nContext";
import { useTheme } from "../../theme/ThemeContext";
import { IconBell, IconChevronDown, IconMoon, IconSearch } from "../icons";

export function Topbar() {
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
      <div className="search">
        <IconSearch />
        <input placeholder={t("searchPh")} aria-label="Search" />
        <kbd>⌘K</kbd>
      </div>
      <div className="top-actions">
        <div className="lang-seg" role="group" aria-label="Language">
          <button aria-pressed={lang === "ko"} onClick={() => setLang("ko")}>한국어</button>
          <button aria-pressed={lang === "en"} onClick={() => setLang("en")}>EN</button>
        </div>
        <button className="icon-btn" aria-label="Notifications">
          <IconBell />
          <span className="ping" />
        </button>
        <button className="icon-btn" aria-label="Toggle theme" onClick={toggle}>
          <IconMoon />
        </button>
        <button className="avatar" aria-label="Account">SY</button>
      </div>
    </header>
  );
}
