import { useTranslation } from "react-i18next";
import type { Company, RiskFinding } from "../../api/apiClient";

export function findingFigureId(finding: RiskFinding): string {
  return `finding:${finding.rule_id}`;
}

/** Findings list shared by the analysis dashboard and the report view. */
export function FindingsList({
  findings,
  reportId,
  company,
  onOpenEvidence,
  onExplainFinding,
}: {
  findings: RiskFinding[];
  reportId: string | null;
  company: Company;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
  onExplainFinding?: (ruleId: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <ul>
      {findings.map((finding) => (
        <li
          key={finding.finding_id}
          className={finding.triggered ? "finding-triggered" : undefined}
        >
          <p>
            {finding.name} —{" "}
            {t(
              finding.label === "risk_finding"
                ? "analysis.labelRiskFinding"
                : "analysis.labelNeutral",
            )}{" "}
            (
            <span className={finding.triggered ? "finding-triggered-label" : undefined}>
              {finding.triggered ? t("analysis.triggered") : t("analysis.notTriggered")}
            </span>
            )
          </p>
          <p>{finding.reason}</p>
          <p>
            <small>
              {finding.evidence.source} — {finding.evidence.formula}
            </small>{" "}
            {reportId ? (
              <button
                type="button"
                aria-label={`${t("analysis.viewEvidence")}: ${finding.name}`}
                onClick={() => onOpenEvidence(company, reportId, findingFigureId(finding))}
              >
                {t("analysis.viewEvidence")}
              </button>
            ) : null}{" "}
            {onExplainFinding ? (
              <button
                type="button"
                aria-label={`${t("analysis.explainFinding")}: ${finding.name}`}
                onClick={() => onExplainFinding(finding.rule_id)}
              >
                {t("analysis.explainFinding")}
              </button>
            ) : null}
          </p>
        </li>
      ))}
    </ul>
  );
}
