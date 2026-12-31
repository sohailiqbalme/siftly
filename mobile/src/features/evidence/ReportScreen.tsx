import { useEffect, useState } from "react";
import { Pressable, Share, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import {
  fetchReport,
  fetchReportExport,
  type Company,
  type CompanyReport,
} from "../../api/apiClient";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { loadErrorMessage } from "../../api/loadErrorMessage";
import { FindingsList } from "../analysis/FindingsList";
import { MetricList } from "../analysis/MetricList";
import { PeerList } from "../analysis/PeerList";
import { TrendChart } from "../analysis/TrendChart";
import { Icon } from "../../components/Icon";
import { plainBackendText, plainTextLabels, plainFigureId } from "../../components/formatFigure";

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    backButton: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 8,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
    buttonText: { fontSize: 16, fontWeight: "600" },
    buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    sectionHeading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
    small: { color: palette.textMuted, fontSize: 14 },
  });
}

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
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [exportMessage, setExportMessage] = useState("");
  const [exportError, setExportError] = useState("");
  const [exporting, setExporting] = useState<string | null>(null);

  // Slice-4 export parity: authenticated export.{json,csv,pdf,xlsx}
  // download (same endpoint as web), then the OS share sheet. Text
  // formats share their body; binary formats share a data URI. No
  // native file-system library is in this build, so saving to a file
  // goes through the share sheet — stated honestly in the UI note.
  const exportReport = (format: "json" | "csv" | "pdf" | "xlsx") => {
    if (!report || exporting) return;
    setExporting(format);
    setExportError("");
    setExportMessage("");
    void fetchReportExport(
      company.company_id,
      report.report_id,
      format,
      i18n.language?.startsWith("ur") ? "ur" : "en",
    ).then(
      async (exported) => {
        setExportMessage(
          t("parity.exportReady", { format: format.toUpperCase(), bytes: exported.byteLength }),
        );
        await Share.share(
          exported.text
            ? { title: exported.filename, message: exported.text }
            : {
                title: exported.filename,
                url: `data:${exported.contentType};base64,${exported.base64 ?? ""}`,
              },
        );
        setExporting(null);
      },
      (err: unknown) => {
        setExportError(loadErrorMessage(err, i18n.language, t("parity.exportError")));
        setExporting(null);
      },
    );
  };

  const retryLoad = () => {
    setLoading(true);
    setError("");
    setAttempt((count) => count + 1);
  };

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
          setError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
          setLoading(false);
        }
      },
    );
    return () => {
      active = false;
    };
    // t/i18n.language only localise error text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company.company_id, attempt]);

  return (
    <View accessibilityLabel={t("report.heading")}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("common.back")}
        onPress={onBack}
        style={({ pressed }: { pressed: boolean }) => [styles.backButton, pressedStyle(pressed)]}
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
        <ErrorWithRetry message={error} onRetry={retryLoad} retryDisabled={loading} />
      ) : null}
      {report === null && !error && !loading ? <Text>{t("report.notAvailable")}</Text> : null}

      {report !== null ? (
        <>
          {(report.sections ?? []).length > 0 ? (
            <>
              <Text accessibilityRole="header" style={styles.sectionHeading}>
                {t("report.sectionsHeading")}
              </Text>
              {report.freshness_note ? (
                <Text>
                  {t("report.freshness")}: {report.freshness_note}
                </Text>
              ) : null}
              {report.quality_note ? (
                <Text>
                  {t("report.quality")}: {report.quality_note}
                </Text>
              ) : null}
              {(report.sections ?? []).map((section) => (
                <Text key={section.section_id} style={styles.small}>
                  {i18n.language?.startsWith("ur") ? section.title_ur : section.title_en} —{" "}
                  {section.kind === "scenario" ? t("report.scenario") : t("report.fact")} —{" "}
                  {section.status === "available"
                    ? t("report.available")
                    : t("report.notAvailableSection")}
                  {section.summary ? `: ${section.summary}` : ""}
                  {section.reason ? `: ${section.reason}` : ""}
                </Text>
              ))}
            </>
          ) : null}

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
            <Text>{plainBackendText(report.metrics.reason, plainTextLabels(t))}</Text>
          )}

          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("report.findingsSection")}
          </Text>
          {report.findings.status === "available" ? (
            (report.findings.findings ?? []).length === 0 ? (
              <Text>{t("analysis.noFindings")}</Text>
            ) : (
              <FindingsList
                findings={report.findings.findings ?? []}
                reportId={report.report_id}
                company={company}
                onOpenEvidence={onOpenEvidence}
              />
            )
          ) : (
            <Text>{plainBackendText(report.findings.reason, plainTextLabels(t))}</Text>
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
            <Text>{plainBackendText(report.peers.reason, plainTextLabels(t))}</Text>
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
                      {plainFigureId(gap.figure_id, i18n.language, plainTextLabels(t))} —{" "}
                      {plainBackendText(gap.reason, plainTextLabels(t))}
                    </Text>
                  ))
                : null}
            </>
          ) : (
            <Text>{plainBackendText(report.data_quality.reason, plainTextLabels(t))}</Text>
          )}

          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("parity.exportHeading")}
          </Text>
          <Text style={styles.small}>{t("parity.exportNote")}</Text>
          {(
            [
              ["json", "company.exportBundleJson"],
              ["csv", "company.exportBundleCsv"],
              ["pdf", "company.exportBundlePdf"],
              ["xlsx", "company.exportBundleXlsx"],
            ] as const
          ).map(([format, labelKey]) => (
            <Pressable
              key={format}
              accessibilityRole="button"
              accessibilityLabel={t(labelKey)}
              accessibilityState={{ disabled: exporting !== null }}
              disabled={exporting !== null}
              onPress={() => exportReport(format)}
              style={({ pressed }: { pressed: boolean }) => [
                styles.backButton,
                pressedStyle(pressed),
              ]}
            >
              <Text style={styles.buttonText}>
                {exporting === format ? t("company.exporting") : t(labelKey)}
              </Text>
            </Pressable>
          ))}
          {exportMessage ? <Text accessibilityLiveRegion="polite">{exportMessage}</Text> : null}
          {exportError ? (
            <Text accessibilityLiveRegion="assertive" style={styles.error}>
              {exportError}
            </Text>
          ) : null}
        </>
      ) : null}
    </View>
  );
}
