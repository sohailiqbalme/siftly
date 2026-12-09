import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  explainFinding,
  explainReport,
  fetchFindings,
  fetchMetrics,
  fetchPeerComparison,
  fetchPeerSuggestions,
  fetchReport,
  type Company,
  type CompanyReport,
  type MetricResult,
  type PeerComparison,
  type RiskFinding,
  type VerifiedExplanation,
} from "../../api/apiClient";
import { ExplainPanel } from "./ExplainPanel";
import { TrendChart } from "./TrendChart";

const DIRECTION_KEYS: Record<string, string> = {
  up: "analysis.directionUp",
  down: "analysis.directionDown",
  flat: "analysis.directionFlat",
};

const POSITION_KEYS: Record<string, string> = {
  above_median: "analysis.positionAbove",
  below_median: "analysis.positionBelow",
  at_median: "analysis.positionAt",
  not_comparable: "analysis.positionNotComparable",
};

const PEER_STATUS_KEYS: Record<string, string> = {
  comparable: "analysis.peerStatusComparable",
  insufficient_peers: "analysis.peerStatusInsufficientPeers",
  not_comparable: "analysis.peerStatusNotComparable",
};

function metricFigureId(metric: MetricResult): string {
  return `metric:${metric.metric_id}:${metric.period_end}`;
}

function findingFigureId(finding: RiskFinding): string {
  return `finding:${finding.rule_id}`;
}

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
  const [loading, setLoading] = useState(true);
  const [metrics, setMetrics] = useState<MetricResult[] | null>(null);
  const [metricsError, setMetricsError] = useState<ApiError | null>(null);
  const [findings, setFindings] = useState<RiskFinding[] | null>(null);
  const [findingsError, setFindingsError] = useState<ApiError | null>(null);
  const [comparison, setComparison] = useState<PeerComparison | null>(null);
  const [comparisonError, setComparisonError] = useState<ApiError | null>(null);
  const [suggestions, setSuggestions] = useState<Company[] | null>(null);
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [reportError, setReportError] = useState<ApiError | null>(null);
  const [explanation, setExplanation] = useState<VerifiedExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [explainError, setExplainError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setMetrics(null);
    setMetricsError(null);
    setFindings(null);
    setFindingsError(null);
    setComparison(null);
    setComparisonError(null);
    setSuggestions(null);
    setReport(null);
    setReportError(null);
    setExplanation(null);
    setExplainError("");
    const companyId = company.company_id;
    void Promise.all([
      fetchMetrics(companyId).then(
        (data) => {
          if (active) setMetrics(data);
        },
        (err: unknown) => {
          if (active && err instanceof ApiError) setMetricsError(err);
        },
      ),
      fetchFindings(companyId).then(
        (data) => {
          if (active) setFindings(data);
        },
        (err: unknown) => {
          if (active && err instanceof ApiError) setFindingsError(err);
        },
      ),
      fetchPeerComparison(companyId).then(
        (data) => {
          if (active) setComparison(data);
        },
        (err: unknown) => {
          if (active && err instanceof ApiError) setComparisonError(err);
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
      fetchReport(companyId).then(
        (data) => {
          if (active) setReport(data);
        },
        (err: unknown) => {
          if (active && err instanceof ApiError) setReportError(err);
        },
      ),
    ]).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [company.company_id]);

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

  const evidenceButton = (figureId: string) =>
    report ? (
      <button type="button" onClick={() => onOpenEvidence(company, report.report_id, figureId)}>
        {t("analysis.viewEvidence")}
      </button>
    ) : null;

  return (
    <section aria-label={t("analysis.heading")}>
      <h2>
        {company.name} — {company.sector} ({company.market_code})
      </h2>
      <p>
        <button type="button" onClick={() => onOpenReport(company)}>
          <Icon name="document" /> {t("report.heading")}
        </button>{" "}
        <button type="button" onClick={() => onOpenAssistant(company)}>
          <Icon name="search" /> {t("assistant.heading")}
        </button>
      </p>

      {loading ? <p role="status">{t("analysis.loading")}</p> : null}

      <h3>{t("analysis.metricsHeading")}</h3>
      {metricsError ? <p role="alert">{metricsError.localizedMessage(i18n.language)}</p> : null}
      {metrics === null && !metricsError && !loading ? <p>{t("analysis.notAvailable")}</p> : null}
      {metrics !== null ? (
        metrics.length === 0 ? (
          <p>{t("analysis.noMetrics")}</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>{t("analysis.metricsHeading")}</th>
                <th>{t("analysis.value")}</th>
                <th>{t("analysis.period")}</th>
                <th>{t("analysis.direction")}</th>
                <th>{t("analysis.evidenceHeading")}</th>
              </tr>
            </thead>
            <tbody>
              {metrics.map((metric) => (
                <tr key={`${metric.metric_id}-${metric.period_end}`}>
                  <td>{metric.name}</td>
                  <td>
                    {metric.status === "computed" ? (
                      (metric.value ?? t("analysis.notAvailable"))
                    ) : (
                      <>
                        {t(
                          metric.status === "not_applicable"
                            ? "analysis.statusNotApplicable"
                            : "analysis.statusInsufficientData",
                        )}
                        {metric.reason ? ` — ${metric.reason}` : ""}
                      </>
                    )}
                  </td>
                  <td>{metric.period_end}</td>
                  <td>{metric.direction ? t(DIRECTION_KEYS[metric.direction] ?? "") : "—"}</td>
                  <td>
                    <small>
                      {metric.evidence.source} — {metric.evidence.formula}
                    </small>{" "}
                    {evidenceButton(metricFigureId(metric))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )
      ) : null}

      <h3>{t("analysis.trendsHeading")}</h3>
      {report?.metrics.chart_series && report.metrics.chart_series.length > 0 ? (
        report.metrics.chart_series.map((series) => (
          <div key={series.metric_id}>
            <h4>{series.name}</h4>
            <TrendChart series={series} />
          </div>
        ))
      ) : (
        <p>
          {reportError ? reportError.localizedMessage(i18n.language) : t("analysis.notAvailable")}
        </p>
      )}

      <h3>{t("analysis.findingsHeading")}</h3>
      {findingsError ? <p role="alert">{findingsError.localizedMessage(i18n.language)}</p> : null}
      {findings !== null ? (
        findings.length === 0 ? (
          <p>{t("analysis.noFindings")}</p>
        ) : (
          <ul>
            {findings.map((finding) => (
              <li key={finding.finding_id}>
                <p>
                  {finding.name} —{" "}
                  {t(
                    finding.label === "risk_finding"
                      ? "analysis.labelRiskFinding"
                      : "analysis.labelNeutral",
                  )}{" "}
                  ({finding.triggered ? t("analysis.triggered") : t("analysis.notTriggered")})
                </p>
                <p>{finding.reason}</p>
                <p>
                  <small>
                    {finding.evidence.source} — {finding.evidence.formula}
                  </small>{" "}
                  {evidenceButton(findingFigureId(finding))}{" "}
                  <button type="button" onClick={() => runExplain("finding", finding.rule_id)}>
                    {t("analysis.explainFinding")}
                  </button>
                </p>
              </li>
            ))}
          </ul>
        )
      ) : null}

      <h3>{t("analysis.peersHeading")}</h3>
      {comparisonError ? (
        <p role="alert">{comparisonError.localizedMessage(i18n.language)}</p>
      ) : null}
      {comparison !== null ? (
        comparison.comparisons && comparison.comparisons.length > 0 ? (
          <table>
            <thead>
              <tr>
                <th>{t("analysis.metricsHeading")}</th>
                <th>{t("analysis.peersHeading")}</th>
                <th>{t("analysis.peerMedian")}</th>
                <th>{t("analysis.peerMin")}</th>
                <th>{t("analysis.peerMax")}</th>
              </tr>
            </thead>
            <tbody>
              {comparison.comparisons.map((peer) => (
                <tr key={peer.metric_id}>
                  <td>{peer.name}</td>
                  <td>
                    {t(PEER_STATUS_KEYS[peer.status] ?? "")}
                    {peer.target_position
                      ? ` — ${t(POSITION_KEYS[peer.target_position] ?? "")}`
                      : ""}
                    {peer.reason ? ` — ${peer.reason}` : ""}
                  </td>
                  <td>{peer.peer_median ?? "—"}</td>
                  <td>{peer.peer_min ?? "—"}</td>
                  <td>{peer.peer_max ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>{t("analysis.noPeers")}</p>
        )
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
      ) : (
        <p>
          {reportError ? reportError.localizedMessage(i18n.language) : t("analysis.notAvailable")}
        </p>
      )}

      <p>
        <button type="button" onClick={() => runExplain("report")} disabled={explaining}>
          {t("analysis.explainReport")}
        </button>
      </p>
      {explaining ? <p role="status">{t("assistant.loading")}</p> : null}
      {explainError ? <p role="alert">{explainError}</p> : null}
      {explanation ? <ExplainPanel explanation={explanation} /> : null}
    </section>
  );
}
