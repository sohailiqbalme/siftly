import { useTranslation } from "react-i18next";
import { EvidenceChip } from "../../components/EvidenceChip";
import { plainDisplayText } from "../../components/plainText";
import type { FilingReference } from "./companyMetrics";
import { useMetricDisplay } from "./useMetricDisplay";

/** Filings tab: the filing/field references the stored report's own
 * evidence records carry. */
export function CompanyFilingsTab({
  filingRefs,
  handleRetry,
}: {
  filingRefs: FilingReference[];
  handleRetry: () => void;
}) {
  const { t } = useTranslation();
  const { periodLabel } = useMetricDisplay();
  return (
    <section className="panel stack">
      <h2>{t("company.filingsHeading")}</h2>
      <p className="muted">{t("company.filingsNote")}</p>
      {filingRefs.length === 0 ? (
        <>
          <p role="status" className="muted">
            {t("company.filingsEmpty")}
          </p>
          <div>
            <button
              type="button"
              className="pill"
              aria-label={`${t("common.retry")}: ${t("company.filingsHeading")}`}
              onClick={handleRetry}
            >
              {t("common.retry")}
            </button>
          </div>
        </>
      ) : (
        <ul className="stack">
          {filingRefs.map((ref) => (
            <li key={`${ref.source}-${ref.filingOrField}-${ref.periodEnd}`} className="row">
              <EvidenceChip source={ref.source} filedDate={null} />
              <span>{plainDisplayText(ref.filingOrField)}</span>
              <span className="muted small">{periodLabel(ref.periodEnd)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
