import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getFindings, getPackages, getSummary } from "../api/client";
import { useWorkspace } from "../api/WorkspaceContext";
import { useI18n } from "../i18n/I18nContext";
import { IconSearch } from "./icons";
import type { FindingsData, SbomPackage } from "../api/types";

interface Sources {
  pkgs: SbomPackage[];
  findings: FindingsData;
  interfaces: string[];
}

interface Item {
  key: string;
  group: string;
  label: string;
  sub?: string;
  badge?: { cls: string; text: string };
  to: string;
}

const PAGES: { label: { ko: string; en: string }; to: string }[] = [
  { label: { ko: "종합 현황", en: "Overview" }, to: "/" },
  { label: { ko: "SBOM 탐색기", en: "SBOM Explorer" }, to: "/sbom" },
  { label: { ko: "진단 결과", en: "Findings" }, to: "/findings" },
  { label: { ko: "영향 경로 분석", en: "Impact Analysis" }, to: "/impact" },
  { label: { ko: "SCTS 평가", en: "SCTS Evaluation" }, to: "/scts" },
  { label: { ko: "리포트", en: "Reports" }, to: "/reports" },
  { label: { ko: "어시스턴트", en: "Assistant" }, to: "/assistant" },
  { label: { ko: "설정", en: "Settings" }, to: "/settings" },
];

interface Props {
  open: boolean;
  onClose: () => void;
}

export function CommandPalette({ open, onClose }: Props) {
  const { lang } = useI18n();
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const [sources, setSources] = useState<Sources | null>(null);
  const { ws, ready } = useWorkspace();
  useEffect(() => { setSources(null); }, [ws]);

  useEffect(() => {
    if (!open) return;
    setQ("");
    setIdx(0);
    setTimeout(() => inputRef.current?.focus(), 0);
    if (!sources && ready) {
      Promise.all([getPackages(ws), getFindings(ws), getSummary(ws)])
        .then(([pkgs, findings, summary]) =>
          setSources({ pkgs, findings, interfaces: summary.reachability.interfaces }),
        )
        .catch(() => setSources({ pkgs: [], findings: { cve: [], config: [], triage: { verifiedNotReachable: 0, reachable: 0, needsEvidence: 0 } }, interfaces: [] }));
    }
  }, [open, sources, ws, ready]);

  const items = useMemo<Item[]>(() => {
    const needle = q.trim().toLowerCase();
    const match = (...hay: (string | undefined)[]) =>
      !needle || hay.some((h) => h?.toLowerCase().includes(needle));
    const out: Item[] = [];

    PAGES.filter((p) => match(p.label.ko, p.label.en)).forEach((p) =>
      out.push({
        key: `page:${p.to}`,
        group: lang === "ko" ? "페이지" : "Pages",
        label: p.label[lang],
        to: p.to,
      }),
    );

    if (sources) {
      sources.pkgs
        .filter((p) => match(p.name, p.purl, p.license))
        .slice(0, needle ? 8 : 4)
        .forEach((p) =>
          out.push({
            key: `pkg:${p.purl}`,
            group: lang === "ko" ? "패키지" : "Packages",
            label: p.name,
            sub: p.version,
            badge: p.vulnerable ? { cls: "crit", text: "CVE" } : undefined,
            to: "/sbom",
          }),
        );

      [...sources.findings.cve, ...sources.findings.config]
        .filter((f) => match(f.id, f.cve, f.pkg, f.title.ko, f.title.en))
        .slice(0, needle ? 6 : 3)
        .forEach((f) =>
          out.push({
            key: `finding:${f.id}`,
            group: lang === "ko" ? "진단" : "Findings",
            label: f.title[lang],
            sub: f.cve ?? f.id,
            badge: { cls: f.severity, text: f.severity.toUpperCase() },
            to: "/findings",
          }),
        );

      sources.interfaces
        .filter((i) => match(i))
        .slice(0, 5)
        .forEach((i) =>
          out.push({
            key: `iface:${i}`,
            group: lang === "ko" ? "핵심 인터페이스" : "Critical interfaces",
            label: i,
            to: "/impact",
          }),
        );
    }
    return out;
  }, [q, sources, lang]);

  const activeIdx = Math.min(idx, Math.max(0, items.length - 1));

  const select = (item: Item) => {
    navigate(item.to);
    onClose();
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setIdx((i) => Math.min(i + 1, items.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setIdx((i) => Math.max(i - 1, 0)); }
    else if (e.key === "Enter" && items[activeIdx]) select(items[activeIdx]);
    else if (e.key === "Escape") onClose();
  };

  if (!open) return null;

  let lastGroup = "";
  return (
    <>
      <div className="cmdk-scrim" onClick={onClose} />
      <div className="cmdk" role="dialog" aria-modal="true" aria-label="Command palette">
        <div className="cmdk-input">
          <IconSearch size={15} />
          <input
            ref={inputRef}
            value={q}
            onChange={(e) => { setQ(e.target.value); setIdx(0); }}
            onKeyDown={onKeyDown}
            placeholder={lang === "ko" ? "패키지, CVE, 인터페이스, 페이지 검색…" : "Search packages, CVEs, interfaces, pages…"}
            aria-label="Search"
          />
          <kbd style={{ font: "600 10px var(--mono)", border: "1px solid var(--border-strong)", borderRadius: 5, padding: "1px 5px", color: "var(--ink-3)" }}>ESC</kbd>
        </div>
        <div className="cmdk-list">
          {items.length === 0 && (
            <div className="cmdk-empty">
              {lang === "ko" ? "검색 결과가 없습니다" : "No results"}
            </div>
          )}
          {items.map((item, i) => {
            const header = item.group !== lastGroup ? item.group : null;
            lastGroup = item.group;
            return (
              <div key={item.key}>
                {header && <div className="cmdk-group">{header}</div>}
                <button
                  className={"cmdk-item" + (i === activeIdx ? " active" : "")}
                  onMouseEnter={() => setIdx(i)}
                  onClick={() => select(item)}
                >
                  <span>{item.label}</span>
                  {item.sub && <span className="mono">{item.sub}</span>}
                  {item.badge && (
                    <span className={`badge ${item.badge.cls} plain cmdk-badge`} style={{ fontSize: 9 }}>
                      {item.badge.text}
                    </span>
                  )}
                </button>
              </div>
            );
          })}
        </div>
        <div className="cmdk-foot">
          <span><kbd>↑↓</kbd>{lang === "ko" ? "이동" : "navigate"}</span>
          <span><kbd>↵</kbd>{lang === "ko" ? "열기" : "open"}</span>
          <span><kbd>esc</kbd>{lang === "ko" ? "닫기" : "close"}</span>
        </div>
      </div>
    </>
  );
}
