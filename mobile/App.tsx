import { useEffect, useState } from "react";
import { I18nManager, Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import { getTextDirection, isRtlLanguage, normalizeLanguage } from "@siftly/i18n";
import { Icon } from "./src/components/Icon";
import type { Company } from "./src/api/apiClient";
import { AnalysisScreen } from "./src/features/analysis/AnalysisScreen";
import { AssistantScreen } from "./src/features/assistant/AssistantScreen";
import { VoicePanel } from "./src/features/assistant/VoicePanel";
import { fetchCurrentUser, type UserProfile } from "./src/features/auth/authClient";
import { LoginScreen } from "./src/features/auth/LoginScreen";
import { CoverPage } from "./src/features/cover/CoverPage";
import { DocsScreen } from "./src/features/docs/DocsScreen";
import { EvidenceScreen } from "./src/features/evidence/EvidenceScreen";
import { ReportScreen } from "./src/features/evidence/ReportScreen";
import { SearchScreen } from "./src/features/search/SearchScreen";
import "./src/i18n";

type AppView =
  | "cover"
  | "docs"
  | "search"
  | "analysis"
  | "report"
  | "evidence"
  | "assistant"
  | "voice"
  | "account";

const GATED_VIEWS: AppView[] = ["search", "analysis", "report", "evidence", "assistant", "voice"];

const NAV_VIEWS: { view: AppView; icon: "home" | "book" | "search" | "user"; labelKey: string }[] =
  [
    { view: "cover", icon: "home", labelKey: "nav.cover" },
    { view: "docs", icon: "book", labelKey: "nav.docs" },
    { view: "search", icon: "search", labelKey: "nav.search" },
    { view: "account", icon: "user", labelKey: "nav.account" },
  ];

const styles = StyleSheet.create({
  button: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 16,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  buttonPressed: {
    opacity: 0.7,
  },
  buttonText: { fontSize: 16, fontWeight: "600" },
  container: { flex: 1, justifyContent: "center", padding: 24 },
  navButton: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 8,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  restartNotice: { fontSize: 14, marginTop: 12 },
  subtitle: { fontSize: 16, marginTop: 8 },
  title: { fontSize: 24, fontWeight: "bold" },
});

/** App shell: the cover page is the default view; the documentation is
 * public; search, analysis, report, evidence, assistant and voice need a
 * login (FR-19.9) and show a clear message instead when signed out. */
export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const direction = getTextDirection(activeLanguage);
  const [showRestartNotice, setShowRestartNotice] = useState(false);
  const [view, setView] = useState<AppView>("cover");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [company, setCompany] = useState<Company | null>(null);
  const [reportId, setReportId] = useState<string | null>(null);
  const [figureId, setFigureId] = useState<string | null>(null);
  const [evidenceReturn, setEvidenceReturn] = useState<"analysis" | "report">("analysis");
  const [gateShown, setGateShown] = useState(false);

  useEffect(() => {
    const shouldBeRtl = isRtlLanguage(activeLanguage);
    if (I18nManager.isRTL !== shouldBeRtl) {
      I18nManager.forceRTL(shouldBeRtl);
    }
  }, [activeLanguage]);

  useEffect(() => {
    let active = true;
    void fetchCurrentUser().then(
      (loaded) => {
        if (active) {
          setUser(loaded);
          setCheckingSession(false);
        }
      },
      () => {
        if (active) setCheckingSession(false);
      },
    );
    return () => {
      active = false;
    };
  }, []);

  const switchLanguage = () => {
    const nextLanguage = activeLanguage === "en" ? "ur" : "en";
    // forceRTL only takes effect after a restart, so tell the user.
    if (isRtlLanguage(nextLanguage) !== isRtlLanguage(activeLanguage)) {
      setShowRestartNotice(true);
    }
    I18nManager.forceRTL(isRtlLanguage(nextLanguage));
    void i18n.changeLanguage(nextLanguage);
  };

  const goTo = (next: AppView) => {
    if (GATED_VIEWS.includes(next) && !user) {
      setGateShown(true);
      setView("account");
      return;
    }
    setGateShown(false);
    setView(next);
  };

  const openEvidence = (nextCompany: Company, nextReportId: string, nextFigureId: string) => {
    setCompany(nextCompany);
    setReportId(nextReportId);
    setFigureId(nextFigureId);
    setEvidenceReturn(view === "report" ? "report" : "analysis");
    setView("evidence");
  };

  const selectCompany = (nextCompany: Company) => {
    setCompany(nextCompany);
    setView("analysis");
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={{ direction }}>
        <Text style={styles.title}>{t("app.title")}</Text>
        <Text style={styles.subtitle}>{t("app.subtitle")}</Text>
        <Pressable
          accessibilityRole="button"
          onPress={switchLanguage}
          style={({ pressed }) => [styles.button, pressed ? styles.buttonPressed : null]}
        >
          <Text style={styles.buttonText}>{t("app.switchLanguage")}</Text>
        </Pressable>
        {showRestartNotice ? (
          <Text style={styles.restartNotice}>{t("app.restartNotice")}</Text>
        ) : null}

        <View>
          {NAV_VIEWS.map((item) => (
            <Pressable
              key={item.view}
              accessibilityRole="button"
              accessibilityLabel={t(item.labelKey)}
              onPress={() => goTo(item.view)}
              style={styles.navButton}
            >
              <View>
                <Icon name={item.icon} />
                <Text style={styles.buttonText}>{t(item.labelKey)}</Text>
              </View>
            </Pressable>
          ))}
        </View>

        {checkingSession ? <Text>{t("auth.loadingSession")}</Text> : null}

        {view === "cover" ? <CoverPage onGoToLogin={() => goTo("account")} /> : null}
        {view === "docs" ? <DocsScreen onBack={() => goTo("cover")} /> : null}
        {view === "account" ? (
          <View>
            {gateShown ? (
              <Text>
                {t("gate.title")} — {t("gate.message")}
              </Text>
            ) : null}
            {user ? (
              <Text>
                {t("auth.profileHeading")} — {user.name} ({user.email})
              </Text>
            ) : (
              <LoginScreen
                onSignedIn={(signedIn) => {
                  setUser(signedIn);
                  setGateShown(false);
                }}
              />
            )}
          </View>
        ) : null}
        {view === "search" ? <SearchScreen onSelect={selectCompany} /> : null}
        {view === "analysis" && company ? (
          <AnalysisScreen
            key={company.company_id}
            company={company}
            onOpenReport={() => goTo("report")}
            onOpenEvidence={openEvidence}
            onOpenAssistant={() => goTo("assistant")}
          />
        ) : null}
        {view === "report" && company ? (
          <ReportScreen
            key={company.company_id}
            company={company}
            onOpenEvidence={openEvidence}
            onBack={() => goTo("analysis")}
          />
        ) : null}
        {view === "evidence" && company && reportId && figureId ? (
          <EvidenceScreen
            key={`${company.company_id}:${reportId}:${figureId}`}
            company={company}
            reportId={reportId}
            figureId={figureId}
            onBack={() => goTo(evidenceReturn)}
          />
        ) : null}
        {view === "assistant" && company ? (
          <AssistantScreen
            key={company.company_id}
            company={company}
            onBack={() => goTo("analysis")}
            onOpenVoice={() => goTo("voice")}
          />
        ) : null}
        {view === "voice" && company ? (
          <VoicePanel key={company.company_id} company={company} onBack={() => goTo("assistant")} />
        ) : null}
      </View>
    </SafeAreaView>
  );
}
