import { useEffect, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import {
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
import { FindingsList } from "./FindingsList";
import { MetricList } from "./MetricList";
import { PeerList } from "./PeerList";
import { TrendChart } from "./TrendChart";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { loadErrorMessage } from "../../api/loadErrorMessage";

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    button: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 12,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
    buttonDisabled: { backgroundColor: palette.beige, borderColor: palette.sage },
    buttonText: { fontSize: 16, fontWeight: "600" },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    row: { marginTop: 8 },
    sectionHeading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
    small: { color: palette.textMuted, fontSize: 14 },
  });
}

export function AnalysisScreen({
  company,
  onOpenReport,
  onOpenEvidence,
  onOpenAssistant,
  onOpenStatements,
}: {
  company: Company;
  onOpenReport: (company: Company) => void;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
  onOpenAssistant: (company: Company) => void;
  onOpenStatements?: (company: Company) => void;
}) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [loading, setLoading] = useState(true);
  const [metrics, setMetrics] = useState<MetricResult[] | null>(null);
  const [metricsError, setMetricsError] = useState("");
  const [findings, setFindings] = useState<RiskFinding[] | null>(null);
  const [findingsError, setFindingsError] = useState("");
  const [comparison, setComparison] = useState<PeerComparison | null>(null);
  const [comparisonError, setComparisonError] = useState("");
  const [suggestions, setSuggestions] = useState<Company[] | null>(null);
  const [suggestionsError, setSuggestionsError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [reportError, setReportError] = useState("");
  const [explanation, setExplanation] = useState<VerifiedExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [explainError, setExplainError] = useState("");
  const [lastExplain, setLastExplain] = useState<{ kind: "report" | "finding"; ruleId?: string }>({
    kind: "report",
  });

  const retryLoad = () => {
    setLoading(true);
    setMetricsError("");
    setFindingsError("");
    setComparisonError("");
    setSuggestionsError("");
    setReportError("");
    setAttempt((count) => count + 1);
  };

  useEffect(() => {
    let active = true;
    const companyId = company.company_id;
    void Promise.all([
      fetchMetrics(companyId).then(
        (data) => {
          if (active) setMetrics(data);
        },
        (err: unknown) => {
          if (active) setMetricsError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        },
      ),
      fetchFindings(companyId).then(
        (data) => {
          if (active) setFindings(data);
        },
        (err: unknown) => {
          if (active)
            setFindingsError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        },
      ),
      fetchPeerComparison(companyId).then(
        (data) => {
          if (active) setComparison(data);
        },
        (err: unknown) => {
          if (active)
            setComparisonError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        },
      ),
      fetchPeerSuggestions(companyId).then(
        (data) => {
          if (active) setSuggestions(data);
        },
        (err: unknown) => {
          if (active) {
            setSuggestionsError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
          }
        },
      ),
      fetchReport(companyId).then(
        (data) => {
          if (active) setReport(data);
        },
        (err: unknown) => {
          if (active) setReportError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        },
      ),
    ]).finally(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
    };
    // t/i18n.language only localise error text; a language switch does
    // not refetch the same backend reads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company.company_id, attempt]);

  const runExplain = (kind: "report" | "finding", ruleId?: string) => {
    if (explaining) return;
    setLastExplain({ kind, ruleId });
    setExplaining(true);
    setExplainError("");
    // The previous explanation stays on screen until the new one
    // arrives; a failed re-ask must not blank it.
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
        setExplainError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        setExplaining(false);
      },
    );
  };

  return (
    <View>
      <Text accessibilityRole="header" style={styles.heading}>
        {company.name} — {company.sector}
      </Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("report.heading")}
        onPress={() => onOpenReport(company)}
        style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
      >
        <Text style={styles.buttonText}>{t("report.heading")}</Text>
      </Pressable>
      {onOpenStatements ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t("parity.statementsHeading")}
          onPress={() => onOpenStatements(company)}
          style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
        >
          <Text style={styles.buttonText}>{t("parity.statementsHeading")}</Text>
        </Pressable>
      ) : null}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("assistant.heading")}
        onPress={() => onOpenAssistant(company)}
        style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
      >
        <Text style={styles.buttonText}>{t("assistant.heading")}</Text>
      </Pressable>

      {loading ? <Text accessibilityLiveRegion="polite">{t("analysis.loading")}</Text> : null}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("analysis.metricsHeading")}
      </Text>
      {metricsError ? (
        <ErrorWithRetry message={metricsError} onRetry={retryLoad} retryDisabled={loading} />
      ) : null}
      {metrics === null && !metricsError ? (
        loading ? (
          <Text accessibilityLiveRegion="polite">{t("analysis.loading")}</Text>
        ) : (
          <Text>{t("analysis.notAvailable")}</Text>
        )
      ) : null}
      {metrics !== null ? (
        metrics.length === 0 ? (
          <Text>{t("analysis.noMetrics")}</Text>
        ) : (
          <MetricList
            metrics={metrics}
            reportId={report?.report_id ?? null}
            company={company}
            onOpenEvidence={onOpenEvidence}
          />
        )
      ) : null}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("analysis.trendsHeading")}
      </Text>
      {report?.metrics.chart_series && report.metrics.chart_series.length > 0 ? (
        report.metrics.chart_series.map((series) => (
          <View key={series.metric_id}>
            <Text accessibilityRole="header">{series.name}</Text>
            <TrendChart series={series} />
          </View>
        ))
      ) : reportError ? (
        <ErrorWithRetry message={reportError} onRetry={retryLoad} retryDisabled={loading} />
      ) : loading ? (
        <Text accessibilityLiveRegion="polite">{t("analysis.loading")}</Text>
      ) : (
        <Text>{t("analysis.notAvailable")}</Text>
      )}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("analysis.findingsHeading")}
      </Text>
      {findingsError ? (
        <ErrorWithRetry message={findingsError} onRetry={retryLoad} retryDisabled={loading} />
      ) : null}
      {findings === null && !findingsError ? (
        loading ? (
          <Text accessibilityLiveRegion="polite">{t("analysis.loading")}</Text>
        ) : (
          <Text>{t("analysis.noFindings")}</Text>
        )
      ) : null}
      {findings !== null ? (
        findings.length === 0 ? (
          <Text>{t("analysis.noFindings")}</Text>
        ) : (
          <FindingsList
            findings={findings}
            reportId={report?.report_id ?? null}
            company={company}
            onOpenEvidence={onOpenEvidence}
            onExplainFinding={(ruleId) => runExplain("finding", ruleId)}
            explaining={explaining}
          />
        )
      ) : null}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("analysis.peersHeading")}
      </Text>
      {comparisonError ? (
        <ErrorWithRetry message={comparisonError} onRetry={retryLoad} retryDisabled={loading} />
      ) : null}
      {comparison === null && !comparisonError ? (
        loading ? (
          <Text accessibilityLiveRegion="polite">{t("analysis.loading")}</Text>
        ) : (
          <Text>{t("analysis.noPeers")}</Text>
        )
      ) : null}
      {comparison !== null ? <PeerList comparison={comparison} /> : null}
      {suggestionsError ? (
        <ErrorWithRetry message={suggestionsError} onRetry={retryLoad} retryDisabled={loading} />
      ) : null}
      {!loading && !suggestionsError && suggestions !== null && suggestions.length === 0 ? (
        <Text>{t("analysis.noSuggestedPeers")}</Text>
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

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("analysis.dataQualityHeading")}
      </Text>
      {report !== null ? (
        <Text>
          {report.data_quality.status === "available"
            ? report.data_quality.provenance_complete
              ? t("report.provenanceComplete")
              : t("report.provenanceGaps")
            : plainBackendText(report.data_quality.reason, plainTextLabels(t))}
        </Text>
      ) : reportError ? (
        <ErrorWithRetry message={reportError} onRetry={retryLoad} retryDisabled={loading} />
      ) : loading ? (
        <Text accessibilityLiveRegion="polite">{t("analysis.loading")}</Text>
      ) : (
        <Text>{t("analysis.notAvailable")}</Text>
      )}

      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("analysis.explainReport")}
        accessibilityState={{ disabled: explaining }}
        onPress={() => runExplain("report")}
        disabled={explaining}
        style={({ pressed }: { pressed: boolean }) => [
          styles.button,
          pressedStyle(pressed),
          explaining ? styles.buttonDisabled : null,
        ]}
      >
        <Text style={styles.buttonText}>{t("analysis.explainReport")}</Text>
      </Pressable>
      <Text>{t("company.explainDisclosure")}</Text>
      {explaining ? <Text accessibilityLiveRegion="polite">{t("assistant.loading")}</Text> : null}
      {explainError ? (
        <ErrorWithRetry
          message={explainError}
          onRetry={() => runExplain(lastExplain.kind, lastExplain.ruleId)}
          retryDisabled={explaining}
        />
      ) : null}
      {explanation ? <ExplainPanel explanation={explanation} /> : null}
    </View>
  );
}
