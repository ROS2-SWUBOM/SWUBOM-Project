import { useI18n } from "../i18n/I18nContext";
import { RobotLoader } from "./RobotLoader";

/* Full-view loading state — centered line-art robot with an orbiting scan ring. */
export function PageLoading() {
  return (
    <div className="page-loading" aria-busy="true">
      <RobotLoader />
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
