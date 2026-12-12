import { useTranslation } from "react-i18next";
import type { CompanyExplanation } from "../../api/client";
import type { CompanyDetail } from "../../api/types";
import { Icon } from "../../components/Icon";
import { ErrorState } from "../../components/ScreenStates";
import { plainDisplayText } from "../../components/plainText";

/**
 * Summary panel: the deterministic line set built from the fetched
 * report (D79), plus the explicit plain-words explanation button
 * labelled with where the verified figures are sent.
 */
export function CompanySummarySection({
  detail,
  explanation,
  explainState,
  handleExplain,
  handleRetry,
}: {
  detail: CompanyDetail;
  explanation: CompanyExplanation | null;
  explainState: "idle" | "loading" | "error";
  handleExplain: () => void;
  handleRetry: () => void;
}) {
  const { t } = useTranslation();
  return (
    <section className="panel" aria-label={t("company.summaryHeading")}>
      <h2>{t("company.summaryHeading")}</h2>
      {detail.summary === "" ? (
        <ErrorState
          message={`${t("analysis.explanationHeading")}: ${t("analysis.notAvailable")}`}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
          retryFocusKey="company"
        />
      ) : (
        <>
          <p>{plainDisplayText(detail.summary)}</p>
          <p role="status">
            <span className="verifier-badge">
              <Icon name="check" size={14} />
              {t("company.summaryDeterministicBadge")}
            </span>
          </p>
          <p className="muted small">{t("company.summaryDeterministicNote")}</p>
          <div className="stack">
            <button
              type="button"
              className="pill"
              onClick={handleExplain}
              disabled={explainState === "loading" || !detail.companyId}
            >
              {explainState === "loading"
                ? t("company.explainLoading")
                : t("company.explainButton")}
            </button>
            <p className="muted small">{t("company.explainDisclosure")}</p>
            {explainState === "error" ? (
              <p role="alert" className="muted">
                {t("company.explainError")}
              </p>
            ) : null}
            {explanation !== null ? (
              <div className="stack">
                <h3>{t("company.explainHeading")}</h3>
                <p>{plainDisplayText(explanation.text)}</p>
                <p className="muted small">
                  {explanation.mode === "llm_verified"
                    ? t("company.explainModeLlm")
                    : t("company.explainModeFallback")}
                </p>
                <p role="status">
                  <span className="verifier-badge">
                    <Icon name="check" size={14} />
                    {explanation.verifierPassed
                      ? t("company.verifierPassed")
                      : t("company.verifierFailed")}
                  </span>
                </p>
              </div>
            ) : null}
          </div>
        </>
      )}
    </section>
  );
}
