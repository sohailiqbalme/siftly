import { Suspense, type Dispatch, type SetStateAction } from "react";
import { useTranslation } from "react-i18next";
import type { UserProfile } from "../../api/client";
import type { ThemeMode } from "../../theme/tokens";
import { ErrorBoundary } from "../system/ErrorBoundary";
import {
  AboutScreen,
  AdminScreen,
  AssistantChatScreen,
  AuthWorkspace,
  CompaniesScreen,
  CompanyReportScreen,
  DocsScreen,
  ErrorPage,
  LandingPage,
  LearnScreen,
  LegalScreen,
  MaintenancePage,
  MarketScreen,
  NotFoundPage,
  OnboardingScreen,
  PeersScreen,
  SavedScreen,
  SearchScreen,
  SettingsScreen,
  SourcesScreen,
  WorkspaceScreen,
} from "./lazyScreens";
import type { View } from "./views";

/**
 * The screen for the current view: one lazy screen per view inside an
 * error boundary and suspense fallback. Routing and session state
 * stay in App; this only maps view to screen.
 */
export function AppScreen({
  view,
  user,
  ticker,
  watchlist,
  assistantQuestion,
  welcomeShown,
  theme,
  goTo,
  selectCompany,
  noteCompany,
  openAssistant,
  askQuestion,
  toggleWatchlist,
  handleUserChange,
  onThemeChange,
  onDismissWelcome,
  onOnboardingFinish,
  onSettingsSignedOut,
  surfaceSlug,
  onOpenSurface,
}: {
  view: View;
  user: UserProfile | null;
  ticker: string | null;
  watchlist: string[];
  assistantQuestion: string | null;
  welcomeShown: boolean;
  theme: ThemeMode;
  goTo: (view: View) => void;
  selectCompany: (ticker: string) => void;
  noteCompany: (ticker: string) => void;
  openAssistant: (ticker: string) => void;
  askQuestion: (question: string) => void;
  toggleWatchlist: (ticker: string) => void;
  handleUserChange: (user: UserProfile | null) => void;
  onThemeChange: Dispatch<SetStateAction<ThemeMode>>;
  onDismissWelcome: () => void;
  onOnboardingFinish: () => void;
  onSettingsSignedOut: () => void;
  surfaceSlug: string | null;
  onOpenSurface: (slug: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <ErrorBoundary key={view} onNavigate={goTo}>
      <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
        {view === "landing" ? (
          <LandingPage
            user={user}
            onNavigate={goTo}
            onOpenSurface={onOpenSurface}
            onSelectCompany={selectCompany}
          />
        ) : null}
        {view === "market" ? (
          <>
            {welcomeShown ? (
              <div className="panel stack" role="status" style={{ marginBottom: 16 }}>
                <h2>{t("onboarding.welcomeHeading")}</h2>
                <p className="muted">{t("onboarding.welcomeBody")}</p>
                <button type="button" className="btn-ghost" onClick={onDismissWelcome}>
                  {t("company.closeModal")}
                </button>
              </div>
            ) : null}
            <MarketScreen onNavigate={goTo} onOpenSurface={onOpenSurface} />
          </>
        ) : null}
        {view === "peers" ? (
          <PeersScreen
            watchlist={watchlist}
            onToggleWatchlist={toggleWatchlist}
            onAskQuestion={askQuestion}
            onSelectCompany={noteCompany}
          />
        ) : null}
        {view === "companies" ? <CompaniesScreen onSelectCompany={selectCompany} /> : null}
        {view === "company" && ticker ? (
          <CompanyReportScreen key={ticker} ticker={ticker} onOpenAssistant={openAssistant} />
        ) : null}
        {view === "assistant" ? (
          <AssistantChatScreen
            key={ticker ?? "none"}
            ticker={ticker}
            companyName={ticker}
            initialQuestion={assistantQuestion ?? undefined}
            onSelectCompany={() => goTo("search")}
          />
        ) : null}
        {view === "sources" ? <SourcesScreen /> : null}
        {view === "saved" ? (
          <SavedScreen onBrowseCompanies={() => goTo("companies")} onOpenLive={selectCompany} />
        ) : null}
        {view === "learn" ? <LearnScreen /> : null}
        {view === "docs" ? <DocsScreen onBack={() => goTo("landing")} /> : null}
        {view === "search" ? <SearchScreen onSelectCompany={selectCompany} /> : null}
        {view === "about" ? <AboutScreen onNavigate={goTo} /> : null}
        {view === "legal-privacy" ? <LegalScreen page="privacy" onNavigate={goTo} /> : null}
        {view === "legal-terms" ? <LegalScreen page="terms" onNavigate={goTo} /> : null}
        {view === "legal-disclosures" ? <LegalScreen page="disclosures" onNavigate={goTo} /> : null}
        {view === "admin" ? <AdminScreen currentUserId={user?.id} /> : null}
        {view === "onboarding" ? (
          <OnboardingScreen
            watchlist={watchlist}
            onToggleWatchlist={toggleWatchlist}
            onFinish={onOnboardingFinish}
          />
        ) : null}
        {view === "settings" && !user ? (
          <AuthWorkspace key="settings" initialTab="login" onUserChange={handleUserChange} />
        ) : null}
        {view === "settings" && user ? (
          <SettingsScreen
            user={user}
            theme={theme}
            watchlist={watchlist}
            onThemeChange={onThemeChange}
            onRemoveWatchlist={toggleWatchlist}
            onUserUpdated={handleUserChange}
            onSignedOut={onSettingsSignedOut}
            onNavigate={goTo}
          />
        ) : null}
        {view === "not-found" ? <NotFoundPage onNavigate={goTo} /> : null}
        {view === "error" ? <ErrorPage onNavigate={goTo} /> : null}
        {view === "maintenance" ? <MaintenancePage onNavigate={goTo} /> : null}
        {view === "workspace" ? (
          <WorkspaceScreen
            slug={surfaceSlug}
            user={user}
            watchlist={watchlist}
            onOpenSurface={onOpenSurface}
            onNavigate={goTo}
            onSelectCompany={selectCompany}
          />
        ) : null}
      </Suspense>
    </ErrorBoundary>
  );
}
