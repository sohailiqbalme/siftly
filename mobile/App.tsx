import { useEffect, useState } from "react";
import {
  I18nManager,
  Linking,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { useTranslation } from "react-i18next";
import { getTextDirection, isRtlLanguage, normalizeLanguage } from "@siftly/i18n";
import { Icon, type IconName } from "./src/components/Icon";
import { LeafMark } from "./src/components/LeafMark";
import type { Company } from "./src/api/apiClient";
import { AnalysisScreen } from "./src/features/analysis/AnalysisScreen";
import { CompanyNotAvailable } from "./src/features/analysis/CompanyNotAvailable";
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
import { LearnScreen } from "./src/features/learn/LearnScreen";
import { LegalScreen } from "./src/features/legal/LegalScreen";
import { MarketScreen } from "./src/features/market/MarketScreen";
import { MoreScreen } from "./src/features/more/MoreScreen";
import { PeersScreen } from "./src/features/peers/PeersScreen";
import { SavedScreen } from "./src/features/saved/SavedScreen";
import { StatementsScreen } from "./src/features/company/StatementsScreen";
import { AccountParityPanel } from "./src/features/auth/AccountParityPanel";
import { SearchScreen } from "./src/features/search/SearchScreen";
import { SettingsScreen } from "./src/features/settings/SettingsScreen";
import { TickerTape } from "./src/features/shell/TickerTape";
import { SourcesScreen } from "./src/features/sources/SourcesScreen";
import { ThemedText as Text } from "./src/theme/ThemedText";
import { ThemeProvider, useTheme } from "./src/theme/ThemeContext";
import { initI18n } from "@siftly/shared";
import { parseDeepLink, type DeepLinkRoute } from "./src/navigation/deepLinks";

initI18n();

type AppView =
  | "cover"
  | "market"
  | "peers"
  | "company"
  | "docs"
  | "search"
  | "analysis"
  | "report"
  | "evidence"
  | "assistant"
  | "voice"
  | "more"
  | "saved"
  | "learn"
  | "sources"
  | "settings"
  | "privacy"
  | "terms"
  | "disclosures"
  | "statements"
  | "account";

type Tab = "market" | "peers" | "company" | "assistant" | "more";

const GATED_VIEWS: AppView[] = [
  "market",
  "peers",
  "company",
  "search",
  "analysis",
  "report",
  "evidence",
  "statements",
  "assistant",
  "voice",
  "saved",
];

const TABS: { tab: Tab; view: AppView; icon: IconName; labelKey: string }[] = [
  { tab: "market", view: "market", icon: "chart", labelKey: "nav.market" },
  { tab: "peers", view: "peers", icon: "table", labelKey: "nav.peers" },
  { tab: "company", view: "company", icon: "search", labelKey: "nav.company" },
  { tab: "assistant", view: "assistant", icon: "message", labelKey: "nav.assistant" },
  { tab: "more", view: "more", icon: "book", labelKey: "nav.more" },
];

function activeTab(view: AppView): Tab {
  if (view === "market") return "market";
  if (view === "peers") return "peers";
  if (["company", "search", "analysis", "report", "evidence", "statements"].includes(view))
    return "company";
  if (view === "assistant" || view === "voice") return "assistant";
  return "more";
}

/**
 * App shell (v6 brief section 9): compact header (leaf mark + wordmark,
 * EN | اردو toggle, honest bell), slim ticker tape under it, and the
 * forest bottom tab bar Market · Peers · Company · Assistant · More
 * with a gold dot on the active tab. The cover page is the public
 * default; deep views need a login (FR-19.9) and show the gate instead
 * when signed out. Docs, Learn, Sources, Legal and Settings are public,
 * as on the web.
 */
function AppShell() {
  const { palette, fonts } = useTheme();
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const direction = getTextDirection(activeLanguage);
  const [showRestartNotice, setShowRestartNotice] = useState(false);
  const [bellNote, setBellNote] = useState(false);
  const [view, setView] = useState<AppView>("cover");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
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
    // in-app direction style still mirrors the layout immediately where
    // React Native allows it.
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

  // Deep links (P03-035): siftly:// routes validated by parseDeepLink.
  // Company-scoped routes apply when that company is loaded; otherwise
  // the user lands on company search rather than a guessed company.
  // Gated views still respect the login gate via goTo.
  useEffect(() => {
    const applyRoute = (route: DeepLinkRoute | null) => {
      if (!route) return;
      if (route.view === "market" || route.view === "docs") {
        goTo(route.view);
        return;
      }
      const scoped: Extract<DeepLinkRoute, { companyId: string }> = route;
      if (!company || company.company_id !== scoped.companyId) {
        goTo("company");
        return;
      }
      if (scoped.view === "evidence") {
        setReportId(scoped.reportId);
        setFigureId(scoped.figureId);
        setEvidenceReturn("analysis");
        goTo("evidence");
      } else if (scoped.view === "report") {
        goTo("report");
      } else {
        goTo("analysis");
      }
    };
    void Linking.getInitialURL().then((url) => applyRoute(url ? parseDeepLink(url) : null));
    const subscription = Linking.addEventListener("url", ({ url }) =>
      applyRoute(parseDeepLink(url)),
    );
    return () => subscription.remove();
    // company/goTo are read at link time; re-subscribing per render
    // would drop the initial-URL handling.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company, user]);

  const styles = StyleSheet.create({
    bellButton: {
      alignItems: "center",
      justifyContent: "center",
      minHeight: 44,
      minWidth: 44,
    },
    button: {
      alignItems: "center",
      backgroundColor: palette.accentButtonBg,
      borderRadius: 999,
      justifyContent: "center",
      marginTop: 16,
      minHeight: 44,
      paddingHorizontal: 20,
    },
    buttonDisabled: { backgroundColor: palette.beige },
    buttonText: { color: palette.accentButtonText, fontSize: 16, fontWeight: "600" },
    container: { backgroundColor: palette.background, flex: 1 },
    content: { padding: 20, paddingBottom: 36 },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    header: {
      alignItems: "center",
      backgroundColor: palette.panel,
      borderBottomColor: palette.border,
      borderBottomWidth: 1,
      flexDirection: "row",
      gap: 10,
      paddingHorizontal: 16,
      paddingVertical: 8,
    },
    headerSpacer: { flex: 1 },
    langButton: {
      alignItems: "center",
      borderColor: palette.olive,
      borderRadius: 999,
      borderWidth: 1,
      justifyContent: "center",
      minHeight: 44,
      paddingHorizontal: 14,
    },
    langText: { fontFamily: fonts.body, fontSize: 14, fontWeight: "700" },
    note: { color: palette.textMuted, fontSize: 14, marginTop: 12 },
    restartNotice: { fontSize: 14, marginTop: 12 },
    scroll: { flex: 1 },
    tab: {
      alignItems: "center",
      flex: 1,
      justifyContent: "center",
      minHeight: 60,
      paddingVertical: 6,
    },
    tabBar: { backgroundColor: palette.sidebarFrom, flexDirection: "row" },
    tabDot: {
      backgroundColor: palette.gold,
      borderRadius: 3,
      height: 6,
      marginTop: 3,
      width: 6,
    },
    tabDotHidden: { height: 6, marginTop: 3, width: 6 },
    tabLabel: { color: palette.sidebarMuted, fontSize: 12, marginTop: 2 },
    tabLabelActive: { color: palette.sidebarText, fontWeight: "700" },
    wordmark: { fontFamily: fonts.display, fontSize: 22, fontWeight: "bold" },
  });

  const tab = activeTab(view);

  return (
    <SafeAreaView style={styles.container}>
      <View style={{ direction }}>
        <View style={styles.header}>
          <LeafMark />
          <Text style={styles.wordmark}>{t("brand.name")}</Text>
          <View style={styles.headerSpacer} />
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("app.switchLanguage")}
            onPress={switchLanguage}
            style={styles.langButton}
          >
            <Text style={styles.langText}>
              {t("shell.languageEn")} | {t("shell.languageUr")}
            </Text>
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("shell.notifications")}
            accessibilityState={{ selected: bellNote }}
            onPress={() => setBellNote((open) => !open)}
            style={styles.bellButton}
          >
            <Icon name="bell" color={palette.olive} />
          </Pressable>
        </View>
        <TickerTape />
        {bellNote ? (
          <Text accessibilityLiveRegion="polite" style={styles.note}>
            {t("shell.notificationsNotAvailable")}
          </Text>
        ) : null}
        {showRestartNotice ? (
          <Text style={styles.restartNotice}>{t("app.restartNotice")}</Text>
        ) : null}
      </View>

      <ScrollView style={styles.scroll}>
        <View style={[styles.content, { direction }]}>
          {checkingSession ? (
            <Text accessibilityLiveRegion="polite">{t("auth.loadingSession")}</Text>
          ) : null}

          {view === "cover" ? <CoverPage onGoToLogin={() => goTo("account")} /> : null}
          {view === "market" ? <MarketScreen /> : null}
          {view === "peers" ? (
            <PeersScreen
              key={company?.company_id ?? "none"}
              company={company}
              onChooseCompany={() => goTo("company")}
            />
          ) : null}
          {view === "company" ? (
            company ? (
              <View>
                <AnalysisScreen
                  key={company.company_id}
                  company={company}
                  onOpenReport={() => goTo("report")}
                  onOpenEvidence={openEvidence}
                  onOpenAssistant={() => goTo("assistant")}
                  onOpenStatements={() => goTo("statements")}
                />
                <CompanyNotAvailable />
              </View>
            ) : (
              <SearchScreen onSelect={selectCompany} />
            )
          ) : null}
          {view === "more" ? <MoreScreen onOpen={(destination) => goTo(destination)} /> : null}
          {view === "saved" ? <SavedScreen onBrowseCompanies={() => goTo("company")} /> : null}
          {view === "learn" ? <LearnScreen /> : null}
          {view === "docs" ? <DocsScreen onBack={() => goTo("more")} /> : null}
          {view === "sources" ? <SourcesScreen /> : null}
          {view === "settings" ? (
            <SettingsScreen
              signedIn={user !== null}
              signingOut={signingOut}
              onSwitchLanguage={switchLanguage}
              onOpenAccount={() => goTo("account")}
              onSignOut={signOut}
            />
          ) : null}
          {view === "privacy" || view === "terms" || view === "disclosures" ? (
            <LegalScreen kind={view} />
          ) : null}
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
                      pressed ? { opacity: 0.7 } : null,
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
              <AccountParityPanel user={user} />
            </View>
          ) : null}
          {view === "search" ? <SearchScreen onSelect={selectCompany} /> : null}
          {view === "analysis" && company ? (
            <View>
              <AnalysisScreen
                key={company.company_id}
                company={company}
                onOpenReport={() => goTo("report")}
                onOpenEvidence={openEvidence}
                onOpenAssistant={() => goTo("assistant")}
                onOpenStatements={() => goTo("statements")}
              />
              <CompanyNotAvailable />
            </View>
          ) : null}
          {view === "report" && company ? (
            <ReportScreen
              key={company.company_id}
              company={company}
              onOpenEvidence={openEvidence}
              onBack={() => goTo("analysis")}
            />
          ) : null}
          {view === "statements" && company ? (
            <StatementsScreen
              key={company.company_id}
              company={company}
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
          {view === "assistant" ? (
            <AssistantScreen
              key={company?.company_id ?? "standalone"}
              company={company}
              onBack={() => goTo(company ? "analysis" : "cover")}
              onOpenVoice={company ? () => goTo("voice") : undefined}
              onChooseCompany={() => goTo("company")}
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

      <View accessibilityLabel={t("nav.bottomNavigation")} style={[styles.tabBar, { direction }]}>
        {TABS.map((item) => {
          const selected = tab === item.tab;
          return (
            <Pressable
              key={item.tab}
              accessibilityRole="button"
              accessibilityLabel={t(item.labelKey)}
              accessibilityState={{ selected }}
              onPress={() => goTo(item.view)}
              style={({ pressed }: { pressed: boolean }) => [
                styles.tab,
                pressed ? { opacity: 0.7 } : null,
              ]}
            >
              <Icon
                name={item.icon}
                color={selected ? palette.sidebarText : palette.sidebarMuted}
              />
              <Text style={[styles.tabLabel, selected ? styles.tabLabelActive : null]}>
                {t(item.labelKey)}
              </Text>
              <View accessible={false} style={selected ? styles.tabDot : styles.tabDotHidden} />
            </Pressable>
          );
        })}
      </View>
    </SafeAreaView>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AppShell />
    </ThemeProvider>
  );
}
