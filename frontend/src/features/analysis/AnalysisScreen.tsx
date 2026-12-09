import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  analyzeCompany,
  buildCompanyReport,
  comparePeers,
  explainFinding,
  explainReport,
  fetchPeerSuggestions,
  fetchReport,
  ingestCompany,
  runRiskRules,
  validateCompany,
  type Company,
  type CompanyReport,
  type VerifiedExplanation,
} from "../../api/apiClient";
import { ExplainPanel } from "./ExplainPanel";
import { FindingsList } from "./FindingsList";
import { MetricTable } from "./MetricTable";
import { PeerTable } from "./PeerTable";
import { TrendChart } from "./TrendChart";

export function AnalysisScreen({
  company,
  onOpenReport,
  onOpenEvidence,
  onOpenAssistant,
}: {
  company: Company;
  onOpenReport: (company: Company) => void;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
  onOpenAssistant: (company: Company) => void;
}) {
  const { t, i18n } = useTranslation();
  const [ingestedCompany, setIngestedCompany] = useState<Company | null>(null);
  const activeCompany =
    ingestedCompany?.company_id === company.company_id ? ingestedCompany : company;
  const [loading, setLoading] = useState(true);
  const [suggestions, setSuggestions] = useState<Company[] | null>(null);
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [reportError, setReportError] = useState<ApiError | null>(null);
  const [explanation, setExplanation] = useState<VerifiedExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [explainError, setExplainError] = useState("");

  // The report already contains metrics, findings and the peer comparison,
  // so one report fetch drives those sections; only peer suggestions are a
  // separate call. When no report exists yet (404) for a searchable company,
  // bootstrap the deterministic pipeline (ingest -> validate -> analyze ->
  // risk -> peers -> report) once so selecting any search result works.
  useEffect(() => {
    let active = true;
    const companyId = company.company_id;
    const ticker = company.external_ids?.ticker?.trim();

    const bootstrapPipeline = async (initialNotFound: ApiError) => {
      let resolved = company;
      try {
        try {
          if (resolved.sector === "Unknown" && ticker) {
            const ingested = await ingestCompany(ticker);
            resolved = ingested.company;
          }
          await validateCompany(companyId);
        } catch (valErr: unknown) {
          if (valErr instanceof ApiError && valErr.status === 404 && ticker) {
            const ingested = await ingestCompany(ticker);
            resolved = ingested.company;
            await validateCompany(companyId);
          } else {
            throw valErr;
          }
        }
        await analyzeCompany(companyId);
        await runRiskRules(companyId);
        const peerList = await fetchPeerSuggestions(companyId).catch(() => []);
        if (peerList.length > 0) {
          await comparePeers(
            companyId,
            peerList.slice(0, 5).map((peer) => peer.company_id),
          ).catch(() => null);
        }
        const built = await buildCompanyReport(companyId);
        if (active) {
          setIngestedCompany(resolved);
          setSuggestions(peerList);
          setReport(built.report);
          setReportError(null);
        }
      } catch (err: unknown) {
        if (active) {
          if (err instanceof ApiError && err.status === 404 && !ticker) {
            setReportError(initialNotFound);
          } else if (err instanceof ApiError) {
            setReportError(err);
          } else {
            setReportError(initialNotFound);
          }
        }
      }
    };

    void Promise.all([
      fetchReport(companyId).then(
        (data) => {
          if (active) setReport(data);
        },
        async (err: unknown) => {
          if (!active || !(err instanceof ApiError)) return;
          if (err.status === 404) {
            await bootstrapPipeline(err);
          } else {
            setReportError(err);
          }
        },
      ),
      fetchPeerSuggestions(companyId).then(
        (data) => {
          if (active) setSuggestions(data);
        },
        () => {
          // Suggestions are a hint only; a failure hides the list, nothing else.
        },
      ),
    ]).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [company]);

  const runExplain = (kind: "report" | "finding", ruleId?: string) => {
    setExplaining(true);
    setExplainError("");
    setExplanation(null);
    const call =
      kind === "report"
        ? explainReport(company.company_id)
        : explainFinding(company.company_id, ruleId ?? "");
    void call.then(
      (data) => {
        setExplanation(data);
        setExplaining(false);
      },
      (err: unknown) => {
        setExplainError(
          err instanceof ApiError ? err.localizedMessage(i18n.language) : t("auth.genericError"),
        );
        setExplaining(false);
      },
    );
  };

  // While loading, only the loading state shows; "not available" and errors
  // render only after loading finishes.
  const noReport = !loading && report === null && !reportError;
  const sectionReason = (reason: string) => reason || t("analysis.notAvailable");

  return (
    <section aria-label={t("analysis.heading")}>
      <h2>
        {activeCompany.name} — {activeCompany.sector} ({activeCompany.market_code})
      </h2>
      <p>
        <button type="button" onClick={() => onOpenReport(activeCompany)}>
          <Icon name="document" /> {t("report.heading")}
        </button>{" "}
        <button type="button" onClick={() => onOpenAssistant(activeCompany)}>
          <Icon name="document" /> {t("assistant.heading")}
        </button>
      </p>

      {loading ? <p role="status">{t("analysis.loading")}</p> : null}
      {reportError ? <p role="alert">{reportError.localizedMessage(i18n.language)}</p> : null}

      <h3>{t("analysis.metricsHeading")}</h3>
      {report !== null ? (
        report.metrics.status === "available" ? (
          (report.metrics.results ?? []).length === 0 ? (
            <p>{t("analysis.noMetrics")}</p>
          ) : (
            <MetricTable
              metrics={report.metrics.results ?? []}
              reportId={report.report_id}
              company={activeCompany}
              onOpenEvidence={onOpenEvidence}
            />
          )
        ) : (
          <p>{sectionReason(report.metrics.reason)}</p>
        )
      ) : noReport ? (
        <p>{t("analysis.notAvailable")}</p>
      ) : null}

      <h3>{t("analysis.trendsHeading")}</h3>
      {report !== null ? (
        report.metrics.chart_series && report.metrics.chart_series.length > 0 ? (
          report.metrics.chart_series.map((series) => (
            <div key={series.metric_id}>
              <h4>{series.name}</h4>
              <TrendChart series={series} />
            </div>
          ))
        ) : (
          <p>
            {report.metrics.status === "available"
              ? t("analysis.notAvailable")
              : sectionReason(report.metrics.reason)}
          </p>
        )
      ) : noReport ? (
        <p>{t("analysis.notAvailable")}</p>
      ) : null}

      <h3>{t("analysis.findingsHeading")}</h3>
      {report !== null ? (
        report.findings.status === "available" ? (
          (report.findings.findings ?? []).length === 0 ? (
            <p>{t("analysis.noFindings")}</p>
          ) : (
            <FindingsList
              findings={report.findings.findings ?? []}
              reportId={report.report_id}
              company={activeCompany}
              onOpenEvidence={onOpenEvidence}
              onExplainFinding={(ruleId) => runExplain("finding", ruleId)}
            />
          )
        ) : (
          <p>{sectionReason(report.findings.reason)}</p>
        )
      ) : noReport ? (
        <p>{t("analysis.notAvailable")}</p>
      ) : null}

      <h3>{t("analysis.peersHeading")}</h3>
      {report !== null ? (
        report.peers.status === "available" ? (
          report.peers.comparison ? (
            <PeerTable comparison={report.peers.comparison} />
          ) : (
            <p>{t("analysis.noPeers")}</p>
          )
        ) : (
          <p>{sectionReason(report.peers.reason)}</p>
        )
      ) : noReport ? (
        <p>{t("analysis.notAvailable")}</p>
      ) : null}
      {suggestions !== null && suggestions.length > 0 ? (
        <>
          <h4>{t("analysis.suggestedPeers")}</h4>
          <ul>
            {suggestions.map((peer) => (
              <li key={peer.company_id}>
                {peer.name} — {peer.sector}
              </li>
            ))}
          </ul>
        </>
      ) : null}

      <h3>{t("analysis.dataQualityHeading")}</h3>
      {report !== null ? (
        <>
          <p>
            {report.data_quality.status === "available"
              ? report.data_quality.provenance_complete
                ? t("report.provenanceComplete")
                : t("report.provenanceGaps")
              : report.data_quality.reason}
          </p>
          {report.data_quality.provenance_gaps && report.data_quality.provenance_gaps.length > 0 ? (
            <ul>
              {report.data_quality.provenance_gaps.map((gap) => (
                <li key={gap.figure_id}>
                  {gap.figure_id} — {gap.reason}
                </li>
              ))}
            </ul>
          ) : null}
        </>
      ) : noReport ? (
        <p>{t("analysis.notAvailable")}</p>
      ) : null}

      <p>
        <button type="button" onClick={() => runExplain("report")} disabled={explaining}>
          {t("analysis.explainReport")}
        </button>
      </p>
      {explaining ? <p role="status">{t("assistant.loading")}</p> : null}
      {explainError ? <p role="alert">{explainError}</p> : null}
      {explanation ? <ExplainPanel explanation={explanation} focusOnMount /> : null}
    </section>
  );
}
