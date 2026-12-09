import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  fetchFigureEvidence,
  fetchReport,
  type Company,
  type CompanyReport,
  type Evidence,
} from "../../api/apiClient";

const OUTPUT_LABEL_KEYS: Record<string, string> = {
  provider_retrieved: "evidence.outputProvider",
  system_calculated: "evidence.outputCalculated",
  rule_produced: "evidence.outputRule",
  llm_generated: "evidence.outputLlm",
};

/** Full Evidence record for one figure in a stored report (FR-9, FR-10). */
export function EvidenceScreen({
  company,
  reportId,
  figureId,
  onBack,
}: {
  company: Company;
  reportId: string;
  figureId: string;
  onBack: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void fetchFigureEvidence(company.company_id, reportId, figureId).then(
      (data) => {
        if (active) {
          setEvidence(data);
          setLoading(false);
        }
        // Best-effort, after the evidence itself: the report resolves the
        // raw figure id to the human metric/finding name. A failure there
        // only falls back to the id, never blocks the evidence.
        void fetchReport(company.company_id).then(
          (reportData) => {
            if (active) setReport(reportData);
          },
          () => undefined,
        );
      },
      (err: unknown) => {
        if (active) {
          if (err instanceof ApiError) setError(err);
          setLoading(false);
        }
      },
    );
    return () => {
      active = false;
    };
  }, [company.company_id, reportId, figureId]);

  // Human name (+ period) for the figure: from the report when it is
  // loaded, otherwise the id itself in readable form. The raw id stays
  // visible underneath for traceability.
  const parts = figureId.split(":");
  const figureKind = parts[0];
  const figureKey = parts[1] ?? "";
  const figurePeriod = parts[2] ?? "";
  const humanizedKey = figureKey.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  let figureLabel =
    figureKind === "metric" && figurePeriod ? `${humanizedKey} — ${figurePeriod}` : humanizedKey;
  if (report) {
    if (figureKind === "metric") {
      const metric = report.metrics?.results?.find((m) => m.metric_id === figureKey);
      if (metric) {
        figureLabel = `${metric.name} — ${metric.period_end}`;
      }
    } else if (figureKind === "finding") {
      const finding = report.findings?.findings?.find((f) => f.rule_id === figureKey);
      if (finding) {
        figureLabel = finding.name;
      }
    }
  }

  return (
    <section aria-label={t("evidence.heading")}>
      <p>
        <button type="button" onClick={onBack}>
          <Icon name="back" /> {t("common.back")}
        </button>
      </p>
      <h2>{t("evidence.heading")}</h2>
      <p>
        {company.name} — {figureLabel}
      </p>
      {figureLabel !== figureId ? (
        <p>
          <small>{figureId}</small>
        </p>
      ) : null}

      {loading ? <p role="status">{t("evidence.loading")}</p> : null}
      {error ? <p role="alert">{error.localizedMessage(i18n.language)}</p> : null}
      {evidence === null && !error && !loading ? <p>{t("evidence.notAvailable")}</p> : null}

      {evidence !== null ? (
        <dl>
          <dt>{t("evidence.source")}</dt>
          <dd>{evidence.source}</dd>
          <dt>{t("evidence.filing")}</dt>
          <dd>{evidence.filing_or_field}</dd>
          <dt>{t("evidence.formula")}</dt>
          <dd>{evidence.formula}</dd>
          <dt>{t("evidence.inputs")}</dt>
          <dd>
            {evidence.inputs && Object.keys(evidence.inputs).length > 0 ? (
              <ul>
                {Object.entries(evidence.inputs).map(([name, value]) => (
                  <li key={name}>
                    {name}: {value}
                  </li>
                ))}
              </ul>
            ) : (
              "—"
            )}
          </dd>
          <dt>{t("evidence.result")}</dt>
          <dd>{evidence.result}</dd>
          <dt>{t("evidence.version")}</dt>
          <dd>{evidence.version}</dd>
          <dt>{t("evidence.outputLabel")}</dt>
          <dd>{t(OUTPUT_LABEL_KEYS[evidence.output_label] ?? "")}</dd>
        </dl>
      ) : null}
    </section>
  );
}
