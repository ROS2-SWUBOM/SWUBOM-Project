import { useApi } from "../api/useApi";
import { getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { LineChart } from "../components/charts/LineChart";
import type { EvidenceMetric } from "../api/types";
import type { DictKey } from "../i18n/dict";

function EvidenceTable({ metrics }: { metrics: EvidenceMetric[] }) {
  const { t } = useI18n();
  return (
    <div className="tbl-wrap">
      <table className="tbl evid-table">
        <thead>
          <tr>
            <th>{t("thMetric")}</th>
            <th className="num">{t("thVal")}</th>
            <th className="num">{t("thW")}</th>
            <th className="num">{t("thContrib")}</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => (
            <tr key={m.labelKey}>
              <td>{t(m.labelKey as DictKey)}</td>
              <td className="num" style={m.negative ? { color: "var(--crit)" } : undefined}>{m.value}</td>
              <td className="num">{m.weight.toFixed(2)}</td>
              <td className="num" style={m.negative ? { color: "var(--crit)" } : undefined}>{m.contrib}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Scts() {
  const { t } = useI18n();
  const { data, error, loading, refetch } = useApi(getSummary);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const { trust, sctsEvidence, trend } = data;

  return (
    <>
      <PageHead
        code="SC·05"
        title={t("scTitle")}
        sub={t("scSub")}
        actions={<span className="badge ok plain" style={{ fontSize: 11 }}>{t("scBase")}</span>}
      />

      <div className="grid">
        <div className="card span-6">
          <div className="card-head">
            <h2 style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <i style={{ width: 9, height: 9, borderRadius: 8, background: "var(--c-apt)" }} />
              <span>{t("behavior")}</span>
            </h2>
            <span className="hint">weight × {trust.behaviorWeight}</span>
          </div>
          <div className="big-score">
            <b>{trust.behavior.toFixed(2)}</b>
            <span>/ 1.00 · <b style={{ color: "var(--c-apt)", fontSize: 12 }}>{t("scNeedsEv")}</b></span>
          </div>
          <div className="trust-meter" style={{ margin: "10px 0 16px" }}>
            <i style={{ width: `${trust.behavior * 100}%`, background: "var(--c-apt)" }} />
          </div>
          <EvidenceTable metrics={sctsEvidence.behavior} />
        </div>

        <div className="card span-6">
          <div className="card-head">
            <h2 style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <i style={{ width: 9, height: 9, borderRadius: 8, background: "var(--accent)" }} />
              <span>{t("impactT")}</span>
            </h2>
            <span className="hint">weight × {trust.impactWeight}</span>
          </div>
          <div className="big-score">
            <b>{trust.impact.toFixed(2)}</b>
            <span>/ 1.00 · <b style={{ color: "var(--good)", fontSize: 12 }}>{t("scComplete")}</b></span>
          </div>
          <div className="trust-meter" style={{ margin: "10px 0 16px" }}>
            <i style={{ width: `${trust.impact * 100}%`, background: "linear-gradient(90deg,var(--accent),var(--accent-2))" }} />
          </div>
          <EvidenceTable metrics={sctsEvidence.impact} />
        </div>

        <div className="card span-12">
          <div className="card-head">
            <h2>{t("scTrendT")}</h2>
            <span className="hint">{t("scTrendH")}</span>
          </div>
          <LineChart
            label="SCTS trend"
            labels={trend.labels}
            max={1.05}
            fmt={(v) => v.toFixed(2)}
            series={[
              { name: "SCTS", data: trend.scts, color: "var(--accent)", area: true },
              { name: "Behavior", data: trend.behavior, color: "var(--c-apt)" },
              { name: "Impact", data: trend.impact, color: "var(--c-ros)" },
            ]}
          />
          <div className="legend">
            <span><i style={{ background: "var(--accent)" }} />SCTS</span>
            <span><i style={{ background: "var(--c-apt)" }} />{t("behavior")}</span>
            <span><i style={{ background: "var(--c-ros)" }} />{t("impactT")}</span>
          </div>
        </div>
      </div>
    </>
  );
}
