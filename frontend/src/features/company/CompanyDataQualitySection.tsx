import { useTranslation } from "react-i18next";
import type { CompanyDetail } from "../../api/types";
import { plainDisplayText } from "../../components/plainText";

/** Data-quality panel: provenance completeness for the report. */
export function CompanyDataQualitySection({ detail }: { detail: CompanyDetail }) {
  const { t } = useTranslation();
  if (!detail.dataQuality) return null;
  return (
    <section className="glass-panel stack">
      <div className="row-between">
        <h2>{t("company.dataQualityHeading")}</h2>
        <span
          className={`badge ${
            detail.dataQuality.provenanceComplete ? "badge-mint" : "badge-amber"
          }`}
        >
          {detail.dataQuality.status === "available"
            ? t("analysis.statusComputed")
            : t("analysis.notAvailable")}
        </span>
      </div>
      {detail.dataQuality.reason ? (
        <p className="muted">{plainDisplayText(detail.dataQuality.reason)}</p>
      ) : null}
    </section>
  );
}
