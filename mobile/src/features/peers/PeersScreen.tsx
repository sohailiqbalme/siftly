import { useEffect, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import {
  fetchPeerComparison,
  fetchProfessionalComparison,
  type ProfessionalComparison,
  fetchPeerSuggestionsDetailed,
  runPeerComparison,
  type Company,
  type PeerComparison,
  type PeerSuggestion,
} from "../../api/apiClient";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { loadErrorMessage } from "../../api/loadErrorMessage";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import { PeerList } from "../analysis/PeerList";

/**
 * Peers tab (v6 brief section 9): the selected company's position
 * against its peers — median and range only, never a ranking — from the
 * same backend comparison the analysis screen uses. With no company
 * chosen it says so and offers company search; sector pills and the
 * full-width number lines of the web page are phase two.
 */
export function PeersScreen({
  company,
  onChooseCompany,
}: {
  company: Company | null;
  onChooseCompany: () => void;
}) {
  const { palette, fonts } = useTheme();
  const { t, i18n } = useTranslation();
  const [comparison, setComparison] = useState<PeerComparison | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(company !== null);
  const [attempt, setAttempt] = useState(0);
  const [suggestion, setSuggestion] = useState<PeerSuggestion | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState("");
  const [professional, setProfessional] = useState<ProfessionalComparison | null>(null);
  const [showProfessional, setShowProfessional] = useState(false);

  const retryLoad = () => {
    setLoading(true);
    setError("");
    setAttempt((count) => count + 1);
  };

  useEffect(() => {
    if (!company) return;
    let active = true;
    void fetchPeerSuggestionsDetailed(company.company_id)
      .then((data) => {
        if (active) setSuggestion(data);
      })
      .catch(() => {
        if (active) setSuggestion(null);
      });
    void fetchPeerComparison(company.company_id).then(
      (data) => {
        if (active) {
          setComparison(data);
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
    // t/i18n.language only localise the error text; refetching on a
    // language switch would repeat the same backend read.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company, attempt]);

  const toggleSelected = (companyId: string) =>
    setSelected((current) =>
      current.includes(companyId)
        ? current.filter((item) => item !== companyId)
        : [...current, companyId],
    );
  const toggleProfessional = () => {
    if (!company) return;
    const next = !showProfessional;
    setShowProfessional(next);
    if (next && professional === null) {
      void fetchProfessionalComparison(company.company_id, suggestion?.included_company_ids ?? [])
        .then((data) => setProfessional(data))
        .catch(() => setProfessional(null));
    }
  };
  const runSelection = (peerIds: string[], mode: "manual" | "automatic") => {
    if (!company) return;
    if (peerIds.length === 0) {
      setRunError(t("peers.selectAtLeastOne"));
      return;
    }
    setRunning(true);
    setRunError("");
    void runPeerComparison(company.company_id, peerIds, mode)
      .then((data) => setComparison(data))
      .catch(() => setRunError(t("peers.comparisonFailed")))
      .finally(() => setRunning(false));
  };

  const styles = StyleSheet.create({
    button: {
      alignItems: "center",
      backgroundColor: palette.accentButtonBg,
      borderRadius: 999,
      justifyContent: "center",
      marginTop: 16,
      minHeight: 44,
      paddingHorizontal: 20,
    },
    buttonText: { color: palette.accentButtonText, fontSize: 16, fontWeight: "600" },
    companyName: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold", marginTop: 12 },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    note: { color: palette.textMuted, fontSize: 15, marginTop: 12 },
  });

  return (
    <View accessibilityLabel={t("nav.peers")}>
      <ScreenTitle title={t("peers.heading")} subtitle={t("peers.subheading")} />
      {company ? (
        <View>
          <Text accessibilityRole="header" style={styles.companyName}>
            {company.name}
          </Text>
          <Text style={styles.note}>{t("peers.manualHelp")}</Text>
          {(suggestion?.members ?? []).map((member) => (
            <View key={member.company_id}>
              <Pressable
                accessibilityRole="checkbox"
                accessibilityState={{ checked: selected.includes(member.company_id) }}
                accessibilityLabel={member.ticker || member.name || member.company_id}
                onPress={() => toggleSelected(member.company_id)}
                style={({ pressed }: { pressed: boolean }) => [
                  styles.button,
                  pressedStyle(pressed),
                ]}
              >
                <Text style={styles.buttonText}>
                  {selected.includes(member.company_id) ? "[x] " : "[ ] "}
                  {member.ticker || member.name} —{" "}
                  {member.included ? t("peers.included") : t("peers.excluded")}:{" "}
                  {(member.reasons ?? []).join("; ")}
                </Text>
              </Pressable>
              {(member.criteria ?? []).map((criterion) => (
                <Text key={criterion.criterion} style={styles.note}>
                  {criterion.criterion}: {criterion.status}
                  {criterion.detail ? ` — ${criterion.detail}` : ""}
                </Text>
              ))}
            </View>
          ))}
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("peers.runManual")}
            disabled={running}
            onPress={() => runSelection(selected, "manual")}
            style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
          >
            <Text style={styles.buttonText}>{t("peers.runManual")}</Text>
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("peers.runAutomatic")}
            disabled={running}
            onPress={() => runSelection(suggestion?.included_company_ids ?? [], "automatic")}
            style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
          >
            <Text style={styles.buttonText}>{t("peers.runAutomatic")}</Text>
          </Pressable>
          {runError ? <Text style={styles.error}>{runError}</Text> : null}
          {loading ? <Text accessibilityLiveRegion="polite">{t("peers.loading")}</Text> : null}
          {error ? (
            <ErrorWithRetry message={error} onRetry={retryLoad} retryDisabled={loading} />
          ) : null}
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("peers.professionalView")}
            accessibilityState={{ selected: showProfessional }}
            onPress={toggleProfessional}
            style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
          >
            <Text style={styles.buttonText}>{t("peers.professionalView")}</Text>
          </Pressable>
          {showProfessional && professional ? (
            <View>
              <Text accessibilityRole="header" style={styles.companyName}>
                {t("peers.metricGroupsHeading")}
              </Text>
              {Object.entries(professional.metric_groups ?? {}).map(([group, metricIds]) => (
                <Text key={group} style={styles.note}>
                  {group}:{" "}
                  {metricIds.length > 0 ? metricIds.join(", ") : t("analysis.notAvailable")}
                </Text>
              ))}
              <Text accessibilityRole="header" style={styles.companyName}>
                {t("peers.commonSizeHeading")}
              </Text>
              {(professional.common_size ?? []).map((entry) => (
                <Text key={entry.company_id} style={styles.note}>
                  {entry.company_id} {entry.period_end ?? ""}:{" "}
                  {entry.status === "available"
                    ? (entry.rows ?? [])
                        .filter((row) => row.status === "computed")
                        .map((row) => `${row.item}=${row.share}`)
                        .join(" | ")
                    : entry.reason}
                </Text>
              ))}
              <Text accessibilityRole="header" style={styles.companyName}>
                {t("peers.trendHeading")}
              </Text>
              {(professional.trends ?? []).slice(0, 12).map((trend) => (
                <Text
                  key={`${trend.company_id}-${trend.metric_id}-${trend.period_type}`}
                  style={styles.note}
                >
                  {trend.company_id} {trend.metric_id}: {t("peers.cagr")}:{" "}
                  {trend.cagr ?? trend.cagr_reason}
                </Text>
              ))}
              {(professional.notes ?? []).map((note) => (
                <Text key={note} style={styles.note}>
                  {note}
                </Text>
              ))}
            </View>
          ) : null}
          {comparison && !loading ? <PeerList comparison={comparison} /> : null}
          {!comparison && !loading && !error ? <Text>{t("analysis.noPeers")}</Text> : null}
        </View>
      ) : (
        <View>
          <Text style={styles.note}>{t("app.viewNeedsCompany")}</Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("peers.chooseCompany")}
            onPress={onChooseCompany}
            style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
          >
            <Text style={styles.buttonText}>{t("peers.chooseCompany")}</Text>
          </Pressable>
        </View>
      )}
    </View>
  );
}
