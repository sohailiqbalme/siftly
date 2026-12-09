import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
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

const styles = StyleSheet.create({
  button: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 12,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  buttonText: { fontSize: 16, fontWeight: "600" },
  heading: { fontSize: 20, fontWeight: "bold" },
  row: { marginTop: 8 },
  sectionHeading: { fontSize: 18, fontWeight: "bold", marginTop: 16 },
  small: { color: "#444444", fontSize: 14 },
});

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
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${t("analysis.viewEvidence")} ${figureId}`}
        onPress={() => onOpenEvidence(company, report.report_id, figureId)}
        style={styles.button}
      >
        <Text style={styles.buttonText}>{t("analysis.viewEvidence")}</Text>
      </Pressable>
    ) : null;

  return (
    <View accessibilityLabel={t("analysis.heading")}>
      <Text style={styles.heading}>
        {company.name} — {company.sector} ({company.market_code})
      </Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("report.heading")}
        onPress={() => onOpenReport(company)}
        style={styles.button}
      >
        <Text style={styles.buttonText}>{t("report.heading")}</Text>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("assistant.heading")}
        onPress={() => onOpenAssistant(company)}
        style={styles.button}
      >
        <Text style={styles.buttonText}>{t("assistant.heading")}</Text>
      </Pressable>

      {loading ? <Text>{t("analysis.loading")}</Text> : null}

      <Text style={styles.sectionHeading}>{t("analysis.metricsHeading")}</Text>
      {metricsError ? <Text>{metricsError.localizedMessage(i18n.language)}</Text> : null}
      {metrics === null && !metricsError && !loading ? (
        <Text>{t("analysis.notAvailable")}</Text>
      ) : null}
      {metrics !== null ? (
        metrics.length === 0 ? (
          <Text>{t("analysis.noMetrics")}</Text>
        ) : (
          metrics.map((metric) => (
            <View key={`${metric.metric_id}-${metric.period_end}`} style={styles.row}>
              <Text>
                {metric.name} —{" "}
                {metric.status === "computed"
                  ? (metric.value ?? t("analysis.notAvailable"))
                  : `${t(
                      metric.status === "not_applicable"
                        ? "analysis.statusNotApplicable"
                        : "analysis.statusInsufficientData",
                    )}${metric.reason ? ` — ${metric.reason}` : ""}`}
              </Text>
              <Text style={styles.small}>
                {metric.period_end}
                {metric.direction ? ` — ${t(DIRECTION_KEYS[metric.direction] ?? "")}` : ""}
              </Text>
              <Text style={styles.small}>
                {metric.evidence.source} — {metric.evidence.formula}
              </Text>
              {evidenceButton(metricFigureId(metric))}
            </View>
          ))
        )
      ) : null}

      <Text style={styles.sectionHeading}>{t("analysis.trendsHeading")}</Text>
      {report?.metrics.chart_series && report.metrics.chart_series.length > 0 ? (
        report.metrics.chart_series.map((series) => (
          <View key={series.metric_id}>
            <Text>{series.name}</Text>
            <TrendChart series={series} />
          </View>
        ))
      ) : (
        <Text>
          {reportError ? reportError.localizedMessage(i18n.language) : t("analysis.notAvailable")}
        </Text>
      )}

      <Text style={styles.sectionHeading}>{t("analysis.findingsHeading")}</Text>
      {findingsError ? <Text>{findingsError.localizedMessage(i18n.language)}</Text> : null}
      {findings !== null ? (
        findings.length === 0 ? (
          <Text>{t("analysis.noFindings")}</Text>
        ) : (
          findings.map((finding) => (
            <View key={finding.finding_id} style={styles.row}>
              <Text>
                {finding.name} —{" "}
                {t(
                  finding.label === "risk_finding"
                    ? "analysis.labelRiskFinding"
                    : "analysis.labelNeutral",
                )}{" "}
                ({finding.triggered ? t("analysis.triggered") : t("analysis.notTriggered")})
              </Text>
              <Text>{finding.reason}</Text>
              <Text style={styles.small}>
                {finding.evidence.source} — {finding.evidence.formula}
              </Text>
              {evidenceButton(findingFigureId(finding))}
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`${t("analysis.explainFinding")} ${finding.rule_id}`}
                onPress={() => runExplain("finding", finding.rule_id)}
                style={styles.button}
              >
                <Text style={styles.buttonText}>{t("analysis.explainFinding")}</Text>
              </Pressable>
            </View>
          ))
        )
      ) : null}

      <Text style={styles.sectionHeading}>{t("analysis.peersHeading")}</Text>
      {comparisonError ? <Text>{comparisonError.localizedMessage(i18n.language)}</Text> : null}
      {comparison !== null ? (
        comparison.comparisons && comparison.comparisons.length > 0 ? (
          comparison.comparisons.map((peer) => (
            <View key={peer.metric_id} style={styles.row}>
              <Text>
                {peer.name} — {t(PEER_STATUS_KEYS[peer.status] ?? "")}
                {peer.target_position ? ` — ${t(POSITION_KEYS[peer.target_position] ?? "")}` : ""}
                {peer.reason ? ` — ${peer.reason}` : ""}
              </Text>
              <Text>
                {t("analysis.peerMedian")}: {peer.peer_median ?? "—"} — {t("analysis.peerMin")}:{" "}
                {peer.peer_min ?? "—"} — {t("analysis.peerMax")}: {peer.peer_max ?? "—"}
              </Text>
            </View>
          ))
        ) : (
          <Text>{t("analysis.noPeers")}</Text>
        )
      ) : null}
      {suggestions !== null && suggestions.length > 0 ? (
        <View>
          <Text>{t("analysis.suggestedPeers")}</Text>
          {suggestions.map((peer) => (
            <Text key={peer.company_id}>
              {peer.name} — {peer.sector}
            </Text>
          ))}
        </View>
      ) : null}

      <Text style={styles.sectionHeading}>{t("analysis.dataQualityHeading")}</Text>
      {report !== null ? (
        <Text>
          {report.data_quality.status === "available"
            ? report.data_quality.provenance_complete
              ? t("report.provenanceComplete")
              : t("report.provenanceGaps")
            : report.data_quality.reason}
        </Text>
      ) : (
        <Text>
          {reportError ? reportError.localizedMessage(i18n.language) : t("analysis.notAvailable")}
        </Text>
      )}

      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("analysis.explainReport")}
        onPress={() => runExplain("report")}
        style={styles.button}
      >
        <Text style={styles.buttonText}>{t("analysis.explainReport")}</Text>
      </Pressable>
      {explaining ? <Text>{t("assistant.loading")}</Text> : null}
      {explainError ? <Text>{explainError}</Text> : null}
      {explanation ? <ExplainPanel explanation={explanation} /> : null}
    </View>
  );
}
