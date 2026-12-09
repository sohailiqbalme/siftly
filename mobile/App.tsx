import { useEffect, useState } from "react";
import {
  I18nManager,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useTranslation } from "react-i18next";
import { getTextDirection, isRtlLanguage, normalizeLanguage } from "@siftly/i18n";
import { Icon } from "./src/components/Icon";
import type { Company } from "./src/api/apiClient";
import { AnalysisScreen } from "./src/features/analysis/AnalysisScreen";
import { AssistantScreen } from "./src/features/assistant/AssistantScreen";
import { VoicePanel } from "./src/features/assistant/VoicePanel";
import {
  AuthApiError,
  fetchCurrentUser,
  logoutAccount,
  type UserProfile,
} from "./src/features/auth/authClient";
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
  buttonDisabled: {
    backgroundColor: "#e8e8e8",
    borderColor: "#888888",
  },
  buttonFocused: {
    borderColor: "#000000",
    borderWidth: 2,
  },
  buttonPressed: {
    opacity: 0.7,
  },
  buttonText: { fontSize: 16, fontWeight: "600" },
  // No justifyContent here: the screen content scrolls (B01), so centring
  // would push tall screens off the top and bottom of the viewport.
  container: { flex: 1, padding: 24 },
  error: { color: "#b00020", fontSize: 14, fontWeight: "bold", marginTop: 8 },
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
  navButtonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
  restartNotice: { fontSize: 14, marginTop: 12 },
  scroll: { flex: 1 },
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
  const [focusedControl, setFocusedControl] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);
  const [signedOutMessage, setSignedOutMessage] = useState("");
  const [signOutError, setSignOutError] = useState("");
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
    // forceRTL only takes effect after a restart, so tell the user. The
    // in-app direction style (both Views take `direction`) still mirrors
    // the layout immediately where React Native allows it.
    if (isRtlLanguage(nextLanguage) !== isRtlLanguage(activeLanguage)) {
      setShowRestartNotice(true);
    }
    I18nManager.forceRTL(isRtlLanguage(nextLanguage));
    void i18n.changeLanguage(nextLanguage);
  };

  const signOut = () => {
    if (signingOut) {
      return;
    }
    setSigningOut(true);
    setSignedOutMessage("");
    setSignOutError("");
    void logoutAccount().then(
      (res) => {
        setUser(null);
        setGateShown(false);
        setSignedOutMessage(
          normalizeLanguage(i18n.language) === "ur" && res.message_ur
            ? res.message_ur
            : res.message,
        );
        setSigningOut(false);
      },
      (err: unknown) => {
        setSignOutError(
          err instanceof AuthApiError
            ? err.localizedMessage(i18n.language)
            : t("auth.genericError"),
        );
        setSigningOut(false);
      },
    );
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
          onFocus={() => setFocusedControl("language")}
          onBlur={() => setFocusedControl(null)}
          style={({ pressed, focused }: { pressed: boolean; focused?: boolean }) => [
            styles.button,
            pressed ? styles.buttonPressed : null,
            focused || focusedControl === "language" ? styles.buttonFocused : null,
          ]}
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
              onFocus={() => setFocusedControl(item.view)}
              onBlur={() => setFocusedControl(null)}
              style={({ pressed, focused }: { pressed: boolean; focused?: boolean }) => [
                styles.navButton,
                pressed ? styles.buttonPressed : null,
                focused || focusedControl === item.view ? styles.buttonFocused : null,
              ]}
            >
              <View style={styles.navButtonContent}>
                <Icon name={item.icon} />
                <Text style={styles.buttonText}>{t(item.labelKey)}</Text>
              </View>
            </Pressable>
          ))}
        </View>
      </View>

      <ScrollView style={styles.scroll}>
        <View style={{ direction }}>
          {checkingSession ? (
            <Text accessibilityLiveRegion="polite">{t("auth.loadingSession")}</Text>
          ) : null}

          {view === "cover" ? <CoverPage onGoToLogin={() => goTo("account")} /> : null}
          {view === "docs" ? <DocsScreen onBack={() => goTo("cover")} /> : null}
          {view === "account" ? (
            <View>
              {gateShown ? (
                <Text>
                  {t("gate.title")} — {t("gate.message")}
                </Text>
              ) : null}
              {signedOutMessage ? (
                <Text accessibilityLiveRegion="polite">{signedOutMessage}</Text>
              ) : null}
              {signOutError ? (
                <Text accessibilityLiveRegion="assertive" style={styles.error}>
                  {signOutError}
                </Text>
              ) : null}
              {user ? (
                <View>
                  <Text>
                    {t("auth.profileHeading")} — {user.name} ({user.email})
                  </Text>
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel={t("auth.signOut")}
                    accessibilityState={{ disabled: signingOut }}
                    onPress={signOut}
                    disabled={signingOut}
                    style={({ pressed }: { pressed: boolean }) => [
                      styles.button,
                      pressed ? styles.buttonPressed : null,
                      signingOut ? styles.buttonDisabled : null,
                    ]}
                  >
                    <Text style={styles.buttonText}>
                      {signingOut ? t("auth.pleaseWait") : t("auth.signOut")}
                    </Text>
                  </Pressable>
                </View>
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
            <VoicePanel
              key={company.company_id}
              company={company}
              onBack={() => goTo("assistant")}
            />
          ) : null}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
