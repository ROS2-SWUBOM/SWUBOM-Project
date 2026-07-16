import { useI18n } from "../i18n/I18nContext";

/* Skeleton shown while page data loads — mirrors the KPI + panel layout
   so the page doesn't jump when content arrives. */
export function PageLoading() {
  return (
    <div className="grid" aria-busy="true" aria-label="Loading">
      {[0, 1, 2, 3].map((i) => (
        <div className="card kpi skeleton" key={i}>
          <div className="sk-line" style={{ width: "45%" }} />
          <div className="sk-block" style={{ height: 42, width: "60%" }} />
          <div className="sk-line" style={{ width: "35%" }} />
        </div>
      ))}
      <div className="card span-7 skeleton" style={{ minHeight: 260 }}>
        <div className="sk-line" style={{ width: "30%" }} />
        <div className="sk-block" style={{ height: 180 }} />
      </div>
      <div className="card span-5 skeleton" style={{ minHeight: 260 }}>
        <div className="sk-line" style={{ width: "40%" }} />
        <div className="sk-block" style={{ height: 180 }} />
      </div>
    </div>
  );
}

interface ErrorProps {
  error: Error | null;
  onRetry?: () => void;
}

export function PageError({ error, onRetry }: ErrorProps) {
  const { lang } = useI18n();
  return (
    <div className="card" role="alert" style={{ borderColor: "color-mix(in srgb,var(--crit) 45%,transparent)" }}>
      <div className="card-head">
        <h2 style={{ color: "var(--crit)" }}>
          {lang === "ko" ? "데이터를 불러오지 못했습니다" : "Failed to load data"}
        </h2>
      </div>
      <p style={{ margin: 0, fontSize: 12.5, color: "var(--ink-2)", lineHeight: 1.6 }}>
        {lang === "ko"
          ? "파이프라인 데이터(public/data/*.json)를 읽을 수 없습니다. export 스크립트 실행 여부를 확인해주세요."
          : "Could not read pipeline data (public/data/*.json). Check that the export script has been run."}
      </p>
      {error && (
        <p className="mono" style={{ margin: "8px 0 0", fontSize: 11, color: "var(--ink-3)" }}>
          {String(error)}
        </p>
      )}
      {onRetry && (
        <button className="btn" style={{ marginTop: 14 }} onClick={onRetry}>
          {lang === "ko" ? "다시 시도" : "Retry"}
        </button>
      )}
    </div>
  );
}
