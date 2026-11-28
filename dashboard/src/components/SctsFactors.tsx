import { useI18n } from "../i18n/I18nContext";
import { Num } from "./Num";
import type { TrustScores } from "../api/types";

/* SCTS v2.1 (6요소) — 민서 계산값을 그대로 막대로 표시한다. 대시보드에서 합산·재계산하지 않는다.
   기존 2요소(Behavior/Impact) 게이지 막대와 모델이 달라 같은 자리에 섞지 않는다. */
export function SctsFactors({ trust, compact = false }: { trust: TrustScores; compact?: boolean }) {
  const { t, lang } = useI18n();
  const factors = trust.factors ?? [];
  return (
    <div className="scts-factors" role="group" aria-label="SCTS v2.1 factors">
      {!compact && <p className="hero-note" style={{ margin: "0 0 6px" }}>{t("scV21Note")}</p>}
      {factors.map((f, i) => (
        <div className="tm-row" key={f.key}>
          <span>{f.label[lang]}<small>weight × {f.weight}</small></span>
          <div className="tm-track" style={{ height: compact ? 10 : 14 }}>
            <i className="grow-x" style={{ width: `${f.value * 100}%`, background: i % 2 ? "var(--accent)" : "var(--c-apt)", animationDelay: `${i * 60}ms` }} />
          </div>
          <b><Num value={f.value} decimals={2} /></b>
        </div>
      ))}
      {trust.source && <p className="mono im-src" style={{ marginTop: 6 }}>{t("imSource")}: {trust.source}</p>}
    </div>
  );
}
