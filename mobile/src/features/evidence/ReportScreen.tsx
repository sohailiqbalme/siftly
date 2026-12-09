import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ApiError, fetchReport, type Company, type CompanyReport } from "../../api/apiClient";
import { FindingsList } from "../analysis/FindingsList";
import { MetricList } from "../analysis/MetricList";
import { PeerList } from "../analysis/PeerList";
import { TrendChart } from "../analysis/TrendChart";
import { Icon } from "../../components/Icon";

const styles = StyleSheet.create({
  backButton: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginBottom: 8,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  buttonText: { fontSize: 16, fontWeight: "600" },
  buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
  error: { color: "#b00020", fontSize: 14, fontWeight: "bold", marginTop: 8 },
  heading: { fontSize: 20, fontWeight: "bold" },
  sectionHeading: { fontSize: 18, fontWeight: "bold", marginTop: 16 },
  small: { color: "#444444", fontSize: 14 },
});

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
    <View accessibilityLabel={t("report.heading")}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("common.back")}
        onPress={onBack}
        style={styles.backButton}
      >
        <View style={styles.buttonContent}>
          <Icon name="back" />
          <Text style={styles.buttonText}>{t("common.back")}</Text>
        </View>
      </Pressable>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("report.heading")} — {company.name}
      </Text>
      <Text>{t("app.educationalNotice")}</Text>

      {loading ? <Text accessibilityLiveRegion="polite">{t("report.loading")}</Text> : null}
      {error ? (
        <Text accessibilityLiveRegion="assertive" style={styles.error}>
          {error.localizedMessage(i18n.language)}
        </Text>
      ) : null}
      {report === null && !error && !loading ? <Text>{t("report.notAvailable")}</Text> : null}

      {report !== null ? (
        <>
          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("report.metricsSection")}
          </Text>
          {report.metrics.status === "available" ? (
            <>
              <MetricList
                metrics={report.metrics.results ?? []}
                reportId={report.report_id}
                company={company}
                onOpenEvidence={onOpenEvidence}
              />
              {report.metrics.chart_series?.map((series) => (
                <View key={series.metric_id}>
                  <Text accessibilityRole="header">{series.name}</Text>
                  <TrendChart series={series} />
                </View>
              ))}
            </>
          ) : (
            <Text>{report.metrics.reason}</Text>
          )}

          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("report.findingsSection")}
          </Text>
          {report.findings.status === "available" ? (
            <FindingsList
              findings={report.findings.findings ?? []}
              reportId={report.report_id}
              company={company}
              onOpenEvidence={onOpenEvidence}
            />
          ) : (
            <Text>{report.findings.reason}</Text>
          )}

          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("report.peersSection")}
          </Text>
          {report.peers.status === "available" ? (
            report.peers.comparison ? (
              <PeerList comparison={report.peers.comparison} />
            ) : (
              <Text>{t("analysis.noPeers")}</Text>
            )
          ) : (
            <Text>{report.peers.reason}</Text>
          )}

          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("report.dataQualitySection")}
          </Text>
          {report.data_quality.status === "available" ? (
            <>
              <Text>
                {report.data_quality.provenance_complete
                  ? t("report.provenanceComplete")
                  : t("report.provenanceGaps")}
              </Text>
              {report.data_quality.provenance_gaps && report.data_quality.provenance_gaps.length > 0
                ? report.data_quality.provenance_gaps.map((gap) => (
                    <Text key={gap.figure_id} style={styles.small}>
                      {gap.figure_id} — {gap.reason}
                    </Text>
                  ))
                : null}
            </>
          ) : (
            <Text>{report.data_quality.reason}</Text>
          )}
        </>
      ) : null}
    </View>
  );
}
