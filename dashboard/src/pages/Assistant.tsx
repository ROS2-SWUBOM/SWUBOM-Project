import { useEffect, useMemo, useRef, useState } from "react";
import { useI18n } from "../i18n/I18nContext";
import { IconRobot } from "../components/icons";
import { botReply, cardHtml, CHAT } from "./assistantScript";
import { useWsApi } from "../api/WorkspaceContext";
import { getImpact } from "../api/client";
import { PageHead } from "../components/PageHead";

interface Msg {
  role: "user" | "bot";
  html?: string; // bot messages (scripted markup)
  text?: string; // user messages (plain text)
  time: string;
}

function BotAvatar() {
  return <span className="bot-ava"><IconRobot size={17} /></span>;
}

export function Assistant() {
  const { lang, t } = useI18n();
  const impact = useWsApi(getImpact);
  const script = CHAT[lang];
  const bodyRef = useRef<HTMLDivElement>(null);
  const [input, setInput] = useState("");
  const [extra, setExtra] = useState<Msg[]>([]);

  const intro = useMemo<Msg[]>(
    () => [
      { role: "user", text: script.q, time: script.t1 },
      { role: "bot", html: script.a.replace("__CARD__", cardHtml(script.card)), time: script.t2 },
    ],
    [script],
  );

  /* language switch resets the scripted conversation */
  useEffect(() => setExtra([]), [lang]);

  const messages = [...intro, ...extra];

  useEffect(() => {
    const el = bodyRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages.length]);

  function send(text: string) {
    if (!text.trim()) return;
    setExtra((m) => [...m, { role: "user", text, time: script.now }]);
    setInput("");
    setTimeout(() => {
      setExtra((m) => [...m, { role: "bot", html: botReply(script, text), time: script.ev }]);
    }, 420);
  }

  /* 스크립트 데모(PyYAML 예시)는 CRG v3 실측 워크스페이스와 맞지 않으므로 보여주지 않는다 */
  if (impact.data?.kind === "crg_v3") {
    return (
      <>
        <PageHead code="AS·07" title="SWUBOM Assistant" sub="" />
        <div className="scts-pending" role="note"><span>{t("asV3Notice")}</span></div>
        {impact.data.llm && (() => {
          const l = impact.data.llm;
          const stats = t("asLlmStats")
            .replace("{all}", String(l.runsPassed + l.runsFailed)).replace("{pass}", String(l.runsPassed)).replace("{fail}", String(l.runsFailed))
            .replace("{lt}", String(l.linkedTop[0])).replace("{ltc}", String(l.linkedTop[1]))
            .replace("{la}", String(l.linkedAlt[0])).replace("{lac}", String(l.linkedAlt[1]))
            .replace("{rt}", String(l.rawTop[0])).replace("{rtc}", String(l.rawTop[1]))
            .replace("{ra}", String(l.rawAlt[0])).replace("{rac}", String(l.rawAlt[1]));
          return (
            <section className="card im-llm" style={{ marginTop: 16 }}>
              <div className="card-head">
                <h2>{t("asLlmT")}</h2>
                <span className="hint mono">{l.model} · temperature {l.temperature}</span>
              </div>
              <p className="im-llm-label">
                <span className="badge high plain">{t("asLlmBadge")}</span>
                <span>{t("asLlmLabel").replace("{pass}", String(l.runsPassed)).replace("{all}", String(l.runsPassed + l.runsFailed))}</span>
              </p>
              <blockquote className="im-llm-text">{l.summary}</blockquote>
              {l.limitations.length > 0 && <p className="mono im-src">limitations: {l.limitations.join(" · ")}</p>}
              <p className="im-note">{stats}</p>
              <p className="mono im-src">{t("imSource")}: {l.source}</p>
            </section>
          );
        })()}
      </>
    );
  }

  return (
    <div className="chat-shell">
      <div className="chat-head">
        <div className="chat-ava"><IconRobot /></div>
        <div style={{ flex: 1 }}>
          <b>SWUBOM Assistant</b>
          <span className="st demo">{t("asDemoStatus")}</span>
        </div>
        <button className="icon-btn" aria-label="Reset conversation" onClick={() => setExtra([])}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 12a9 9 0 109-9 9.7 9.7 0 00-6.7 2.8L3 8" /><path d="M3 3v5h5" />
          </svg>
        </button>
      </div>

      <div className="chat-demo-note" role="note">{t("asDemoNote")}</div>

      <div className="chat-body" ref={bodyRef}>
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div className="msg user" key={i}>
              <div className="bubble">{m.text}</div>
              <span className="t">{m.time}</span>
            </div>
          ) : (
            <div className="msg bot" key={i}>
              <BotAvatar />
              <div className="msg-col">
                <div className="bubble" dangerouslySetInnerHTML={{ __html: m.html ?? "" }} />
                <span className="t">{m.time}</span>
              </div>
            </div>
          ),
        )}
      </div>

      <div className="chat-sugs">
        {script.sugs.map((s) => (
          <button className="chat-sug" key={s} onClick={() => send(s)}>{s}</button>
        ))}
      </div>

      <div className="chat-input">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") send(input); }}
          placeholder={lang === "ko" ? "구성요소, 취약점, 라이선스에 대해 물어보세요…" : "Ask about components, vulnerabilities, licenses…"}
          aria-label="Message"
        />
        <button className="send-btn" aria-label="Send" onClick={() => send(input)}>
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
          </svg>
        </button>
      </div>
    </div>
  );
}
