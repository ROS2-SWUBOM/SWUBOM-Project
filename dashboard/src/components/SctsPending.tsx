import { useI18n } from "../i18n/I18nContext";

/* SCTS 가 산출되지 않은 워크스페이스 (summary.trust.status === "pending").
   숫자 필드는 자리 채움이므로 게이지·점수를 그리지 않고 이 안내만 보여준다. */
export function SctsPending({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <div className={"scts-pending" + (compact ? " compact" : "")} role="note">
      <b>SCTS · {t("scPending")}</b>
      {!compact && <span>{t("scPendingBody")}</span>}
    </div>
  );
}
