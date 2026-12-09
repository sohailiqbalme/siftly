import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { ApiError, fetchReport, type Company, type CompanyReport } from "../../api/apiClient";
import { FindingsList } from "../analysis/FindingsList";
import { MetricTable } from "../analysis/MetricTable";
import { PeerTable } from "../analysis/PeerTable";
import { TrendChart } from "../analysis/TrendChart";

/** Structured company report (FR-10): four sections in a fixed order —
 * metrics + trends, findings, peer comparison, data-quality information —
 * with the FR-14 notice and an evidence view for every figure. */
export function ReportScreen({
  company,
  onOpenEvidence,
  onBack,
}: {
  company: Company;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
  onBack: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void fetchReport(company.company_id).then(
      (data) => {
        if (active) {
          setReport(data);
          setLoading(false);
        }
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
  }, [company.company_id]);

  return (
    <section aria-label={t("report.heading")}>
      <p>
        <button type="button" onClick={onBack}>
          <Icon name="back" /> {t("common.back")}
        </button>
      </p>
      <h2>
        {t("report.heading")} — {company.name}
      </h2>
      <p role="note">{t("app.educationalNotice")}</p>

      {loading ? <p role="status">{t("report.loading")}</p> : null}
      {error ? <p role="alert">{error.localizedMessage(i18n.language)}</p> : null}
      {report === null && !error && !loading ? <p>{t("report.notAvailable")}</p> : null}

      {report !== null ? (
        <>
          <h3>{t("report.metricsSection")}</h3>
          {report.metrics.status === "available" ? (
            <>
              {(report.metrics.results ?? []).length === 0 ? (
                <p>{t("analysis.noMetrics")}</p>
              ) : (
                <MetricTable
                  metrics={report.metrics.results ?? []}
                  reportId={report.report_id}
                  company={company}
                  onOpenEvidence={onOpenEvidence}
                />
              )}
              {report.metrics.chart_series?.map((series) => (
                <div key={series.metric_id}>
                  <h4>{series.name}</h4>
                  <TrendChart series={series} />
                </div>
              ))}
            </>
          ) : (
            <p>{report.metrics.reason}</p>
          )}

          <h3>{t("report.findingsSection")}</h3>
          {report.findings.status === "available" ? (
            (report.findings.findings ?? []).length === 0 ? (
              <p>{t("analysis.noFindings")}</p>
            ) : (
              <FindingsList
                findings={report.findings.findings ?? []}
                reportId={report.report_id}
                company={company}
                onOpenEvidence={onOpenEvidence}
              />
            )
          ) : (
            <p>{report.findings.reason}</p>
          )}

          <h3>{t("report.peersSection")}</h3>
          {report.peers.status === "available" ? (
            report.peers.comparison ? (
              <PeerTable comparison={report.peers.comparison} />
            ) : (
              <p>{t("analysis.noPeers")}</p>
            )
          ) : (
            <p>{report.peers.reason}</p>
          )}

          <h3>{t("report.dataQualitySection")}</h3>
          {report.data_quality.status === "available" ? (
            <>
              <p>
                {report.data_quality.provenance_complete
                  ? t("report.provenanceComplete")
                  : t("report.provenanceGaps")}
              </p>
              {report.data_quality.provenance_gaps &&
              report.data_quality.provenance_gaps.length > 0 ? (
                <ul>
                  {report.data_quality.provenance_gaps.map((gap) => (
                    <li key={gap.figure_id}>
                      {gap.figure_id} — {gap.reason}
                    </li>
                  ))}
                </ul>
              ) : null}
            </>
          ) : (
            <p>{report.data_quality.reason}</p>
          )}
        </>
      ) : null}
    </section>
  );
}
