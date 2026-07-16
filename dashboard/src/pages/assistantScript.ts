/* Scripted assistant demo, ported from the design mockup.
   Bot bubbles contain markup (mono spans, bold) — rendered via
   dangerouslySetInnerHTML; all content is static local data. */
import type { Lang } from "../i18n/dict";

export interface ChatCard {
  sev: string;
  title: string;
  rows: [string, string][];
}

export interface ChatScript {
  q: string;
  a: string; // contains __CARD__ placeholder
  t1: string;
  t2: string;
  now: string;
  ev: string;
  card: ChatCard;
  sugs: string[];
  replies: [RegExp, string][];
  fallback: string;
}

export const CHAT: Record<Lang, ChatScript> = {
  ko: {
    q: "현재 프로젝트에서 가장 주의할 구성요소가 뭐야?",
    a: `현재 스캔(#52) 기준으로 가장 주의가 필요한 구성요소는 <b>PyYAML 5.3.1</b>입니다. 단순 CVSS 점수 때문이 아니라, 취약 함수가 <span class="mono">bt_navigator</span> 파라미터 로딩 경로를 거쳐 핵심 제어 인터페이스 <span class="mono">/cmd_vel</span>까지 <b>도달 가능함이 런타임 증거로 확인</b>되었기 때문입니다.__CARD__업그레이드 시 SCTS가 <b>0.71 → 0.79</b>로 개선될 것으로 예상됩니다. 영향 경로를 그래프로 보여드릴까요?`,
    t1: "오전 09:41",
    t2: "오전 09:41 · 근거: F-0231, Impact P-1",
    now: "지금",
    ev: "지금 · 근거: scan #52",
    card: {
      sev: "Critical",
      title: "PyYAML 5.3.1 — 안전하지 않은 역직렬화",
      rows: [
        ["패키지", `PyYAML 5.3.1 <span class="tag pip" style="margin-left:6px">pip</span>`],
        ["CVE ID", `<span class="mono">CVE-2020-14343</span>`],
        ["CVSS", "<b>9.8</b> (Critical)"],
        ["도달성", `도달 가능 → <span class="mono">/cmd_vel</span> · 신뢰도 94%`],
        ["수정", "<b>5.4 이상</b>으로 업그레이드 — API 호환, 회귀 위험 낮음"],
      ],
    },
    sugs: ["이 CVE의 영향 경로 보여줘", "수정 방법 알려줘", "리포트에 추가"],
    replies: [
      [/경로|path|보여/, `영향 경로 <b>P-1</b>을 하이라이트했습니다. <span class="mono">PyYAML → bt_navigator → /bt_navigator → /cmd_vel</span> — 신뢰도 0.94, 런타임 20 Hz 발행 증거 포함. 영향 경로 분석 탭에서 전체 그래프를 확인하세요.`],
      [/수정|업그레이드|방법|fix/i, `<b>PyYAML 업그레이드 절차</b>:<br>1. <span class="mono">pip install "pyyaml&gt;=5.4"</span> (가상환경 내)<br>2. <span class="mono">yaml.load()</span> 호출부에 <span class="mono">Loader=SafeLoader</span> 명시 — 2개 파일에서 검출<br>3. <span class="mono">colcon build &amp;&amp; swubom rescan</span>으로 재검증<br>완료 시 F-0231이 닫히고 SCTS가 약 0.79로 상승합니다.`],
      [/리포트|report|추가/, `해당 진단(F-0231)과 영향 경로 증거를 다음 리포트 초안에 포함하도록 표시했습니다. 리포트 탭에서 <b>투명성·보안 종합 보고서</b>를 생성하면 반영됩니다.`],
    ],
    fallback: `스캔 #52 데이터 기준으로 답변드립니다. 패키지 이름, CVE ID, 또는 인터페이스(<span class="mono">/cmd_vel</span> 등)를 언급해 주시면 근거와 함께 분석해 드릴게요.`,
  },
  en: {
    q: "Which component should I worry about most right now?",
    a: `Based on the current scan (#52), the component that needs the most attention is <b>PyYAML 5.3.1</b> — not because of the raw CVSS score, but because the vulnerable function has a <b>runtime-verified reachable path</b> through <span class="mono">bt_navigator</span> parameter loading to the critical control interface <span class="mono">/cmd_vel</span>.__CARD__Upgrading is projected to improve SCTS from <b>0.71 → 0.79</b>. Want me to show the impact path on the graph?`,
    t1: "09:41 AM",
    t2: "09:41 AM · evidence: F-0231, Impact P-1",
    now: "now",
    ev: "now · evidence: scan #52",
    card: {
      sev: "Critical",
      title: "PyYAML 5.3.1 — unsafe deserialization",
      rows: [
        ["Package", `PyYAML 5.3.1 <span class="tag pip" style="margin-left:6px">pip</span>`],
        ["CVE ID", `<span class="mono">CVE-2020-14343</span>`],
        ["CVSS", "<b>9.8</b> (Critical)"],
        ["Reachability", `Reachable → <span class="mono">/cmd_vel</span> · confidence 94%`],
        ["Fix", "Upgrade to <b>≥ 5.4</b> — API compatible, low regression risk"],
      ],
    },
    sugs: ["Show the impact path", "How do I fix it?", "Add to report"],
    replies: [
      [/path|show|graph/i, `Highlighted impact path <b>P-1</b>: <span class="mono">PyYAML → bt_navigator → /bt_navigator → /cmd_vel</span> — confidence 0.94, with 20 Hz runtime publish evidence. Open the Impact Analysis tab for the full graph.`],
      [/fix|upgrade|how/i, `<b>PyYAML upgrade procedure</b>:<br>1. <span class="mono">pip install "pyyaml&gt;=5.4"</span> (inside the venv)<br>2. Add <span class="mono">Loader=SafeLoader</span> to <span class="mono">yaml.load()</span> call sites — 2 files detected<br>3. Re-verify with <span class="mono">colcon build &amp;&amp; swubom rescan</span><br>This closes F-0231 and raises SCTS to ≈ 0.79.`],
      [/report|add/i, `Marked finding F-0231 and its impact-path evidence for inclusion in the next report draft. Generate a <b>Transparency &amp; security report</b> in the Reports tab to apply.`],
    ],
    fallback: `Answering from scan #52 data. Mention a package name, CVE ID, or interface (e.g. <span class="mono">/cmd_vel</span>) and I'll analyze it with evidence.`,
  },
};

export function cardHtml(c: ChatCard): string {
  return `<div class="chat-card"><div class="cc-head"><span class="badge crit">${c.sev}</span><b>${c.title}</b></div><dl>${c.rows.map((r) => `<dt>${r[0]}</dt><dd>${r[1]}</dd>`).join("")}</dl></div>`;
}

export function botReply(script: ChatScript, q: string): string {
  for (const [re, ans] of script.replies) if (re.test(q)) return ans;
  return script.fallback;
}
