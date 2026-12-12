import { useTranslation } from "react-i18next";
import type { RiskFindingItem } from "../../api/types";
import { plainDisplayText } from "../../components/plainText";
import { CompanyThresholdDistance } from "./CompanyThresholdDistance";
import type { OpenFigureEvidence } from "./useCompanyReport";
import { useMetricDisplay } from "./useMetricDisplay";

/** Risk-rule findings tiles, each with its evidence receipt. */
export function CompanyRiskSection({
  riskFindings,
  openFigureEvidence,
}: {
  riskFindings: RiskFindingItem[];
  openFigureEvidence: OpenFigureEvidence;
}) {
  const { t } = useTranslation();
  const { periodLabel } = useMetricDisplay();
  if (riskFindings.length === 0) return null;
  return (
    <section className="panel stack">
      <div className="row-between">
        <h2>{t("company.riskRulesHeading")}</h2>
        <span className="badge badge-coral number">{riskFindings.length}</span>
      </div>
      <div className="card-grid-wide">
        {riskFindings.map((finding) => (
          <article key={finding.findingId} className="metric-clay-tile stack">
            <div className="row-between">
              <span className="small muted">{periodLabel(finding.periodEnd)}</span>
              <span className={`badge ${finding.triggered ? "badge-coral" : "badge-mint"}`}>
                {finding.triggered ? t("analysis.triggered") : t("analysis.notTriggered")}
              </span>
            </div>
            <h3>{plainDisplayText(finding.name)}</h3>
            <p className="small muted">{plainDisplayText(finding.reason)}</p>
            <CompanyThresholdDistance distances={finding.thresholdDistances} />
            <div className="row-between">
              <span className="badge">
                {finding.label === "risk_finding"
                  ? t("analysis.labelRiskFinding")
                  : t("analysis.labelNeutral")}
              </span>
              <button
                type="button"
                className="evidence-chip"
                onClick={() =>
                  openFigureEvidence(
                    `finding:${finding.ruleId}`,
                    plainDisplayText(finding.name),
                    finding.evidence,
                    finding.ruleId,
                  )
                }
              >
                {t("analysis.viewEvidence")}
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
