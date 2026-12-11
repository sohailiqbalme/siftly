import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection, normalizeLanguage } from "@siftly/i18n";
import { applyTheme } from "./theme/applyTheme";
import type { ThemeMode } from "./theme/tokens";
import { Icon, type IconName } from "./components/Icon";
import { OfflineBanner } from "./components/ScreenStates";
import {
  fetchCurrentUser,
  logoutAccount,
  setUnauthorizedHandler,
  type UserProfile,
} from "./api/client";
import { AppFooter } from "./features/shell/AppFooter";
import { CommandPalette } from "./features/shell/CommandPalette";
import { Sidebar } from "./features/shell/Sidebar";
import { TickerTape } from "./features/shell/TickerTape";
import { Topbar } from "./features/shell/Topbar";
import { AUTH_VIEWS, GATED_VIEWS, hashForView, parseHash, type View } from "./features/shell/views";
import { isOnboardingDone } from "./features/settings/preferences";
import { ErrorBoundary } from "./features/system/ErrorBoundary";

// Every screen loads on demand: the initial bundle carries the shell
// only, and each screen arrives as its own chunk when first opened.
const AssistantChatScreen = lazy(() =>
  import("./features/assistant/AssistantChatScreen").then((m) => ({
    default: m.AssistantChatScreen,
  })),
);
const AuthWorkspace = lazy(() =>
  import("./features/auth/AuthWorkspace").then((m) => ({ default: m.AuthWorkspace })),
);
const AuthSplitScreen = lazy(() =>
  import("./features/auth/AuthSplitScreen").then((m) => ({ default: m.AuthSplitScreen })),
);
const CompaniesScreen = lazy(() =>
  import("./features/companies/CompaniesScreen").then((m) => ({ default: m.CompaniesScreen })),
);
const CompanyReportScreen = lazy(() =>
  import("./features/company/CompanyReportScreen").then((m) => ({
    default: m.CompanyReportScreen,
  })),
);
const LandingPage = lazy(() =>
  import("./features/landing/LandingPage").then((m) => ({ default: m.LandingPage })),
);
const DocsScreen = lazy(() =>
  import("./features/docs/DocsScreen").then((m) => ({ default: m.DocsScreen })),
);
const MarketScreen = lazy(() =>
  import("./features/market/MarketScreen").then((m) => ({ default: m.MarketScreen })),
);
const PeersScreen = lazy(() =>
  import("./features/peers/PeersScreen").then((m) => ({ default: m.PeersScreen })),
);
const AboutScreen = lazy(() =>
  import("./features/about/AboutScreen").then((m) => ({ default: m.AboutScreen })),
);
const NotFoundPage = lazy(() =>
  import("./features/system/SystemPages").then((m) => ({ default: m.NotFoundPage })),
);
const ErrorPage = lazy(() =>
  import("./features/system/SystemPages").then((m) => ({ default: m.ErrorPage })),
);
const MaintenancePage = lazy(() =>
  import("./features/system/SystemPages").then((m) => ({ default: m.MaintenancePage })),
);
const SavedScreen = lazy(() =>
  import("./features/saved/SavedScreen").then((m) => ({ default: m.SavedScreen })),
);
const SearchScreen = lazy(() =>
  import("./features/search/SearchScreen").then((m) => ({ default: m.SearchScreen })),
);
const AdminScreen = lazy(() =>
  import("./features/admin/AdminScreen").then((m) => ({ default: m.AdminScreen })),
);
const OnboardingScreen = lazy(() =>
  import("./features/onboarding/OnboardingScreen").then((m) => ({
    default: m.OnboardingScreen,
  })),
);
const SettingsScreen = lazy(() =>
  import("./features/settings/SettingsScreen").then((m) => ({ default: m.SettingsScreen })),
);
const SourcesScreen = lazy(() =>
  import("./features/sources/SourcesScreen").then((m) => ({ default: m.SourcesScreen })),
);
const LearnScreen = lazy(() =>
  import("./features/learn/LearnScreen").then((m) => ({ default: m.LearnScreen })),
);
const LegalScreen = lazy(() =>
  import("./features/legal/LegalScreen").then((m) => ({ default: m.LegalScreen })),
);

const VIEW_TITLE_KEYS: Record<View, string | null> = {
  landing: null,
  market: "nav.market",
  peers: "nav.peers",
  companies: "nav.companies",
  company: "nav.company",
  assistant: "nav.assistant",
  saved: "nav.saved",
  learn: "nav.learn",
  docs: "nav.docs",
  sources: "nav.sources",
  search: "nav.search",
  settings: "nav.settings",
  admin: "nav.admin",
  "legal-privacy": "nav.privacy",
  "legal-terms": "nav.terms",
  "legal-disclosures": "nav.disclosures",
  about: "nav.about",
  "not-found": "notFound.title",
  error: "system.errorTitle",
  maintenance: "system.maintenanceTitle",
  login: "auth.signIn",
  register: "auth.createAccount",
  "forgot-password": "auth.resetHeading",
  "reset-password": "auth.resetConfirmHeading",
  "verify-email": "auth.verifyHeading",
  "check-email": "auth.verifyHeading",
  onboarding: "nav.onboarding",
  account: "auth.accountAccess",
};

const BOTTOM_NAV: { view: View; icon: IconName; labelKey: string }[] = [
  { view: "market", icon: "chart", labelKey: "nav.market" },
  { view: "peers", icon: "scale", labelKey: "nav.peers" },
  { view: "companies", icon: "building", labelKey: "nav.companies" },
  { view: "assistant", icon: "message", labelKey: "nav.assistant" },
];

const MORE_NAV: { view: View; labelKey: string }[] = [
  { view: "learn", labelKey: "nav.learn" },
  { view: "sources", labelKey: "nav.sources" },
  { view: "docs", labelKey: "nav.docs" },
  { view: "search", labelKey: "nav.search" },
  { view: "saved", labelKey: "nav.saved" },
  { view: "settings", labelKey: "nav.settings" },
  { view: "about", labelKey: "nav.about" },
];

/** Theme/language/watchlist preferences live on this device only.
 * Login tokens never touch localStorage — the session is an httpOnly
 * cookie set by the backend. */
function storedPreference(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function storePreference(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Private mode: the preference simply does not persist.
  }
}

/**
 * App shell (v6): ticker tape on top; forest sidebar + topbar for app
 * views; landing and auth views run full width. Hash routing for every
 * v6 view; gated views keep the v3 login gate; an expired session
 * (401) routes to login with the gate message.
 */
export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const [theme, setTheme] = useState<ThemeMode>(() =>
    storedPreference("siftly-theme") === "dark" ? "dark" : "light",
  );
  const initialRoute = parseHash(window.location.hash);
  const [view, setView] = useState<View>(initialRoute.view);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [ticker, setTicker] = useState<string | null>(initialRoute.ticker);
  const [watchlist, setWatchlist] = useState<string[]>(() => {
    try {
      const parsed: unknown = JSON.parse(storedPreference("siftly-watchlist") ?? "[]");
      return Array.isArray(parsed)
        ? parsed.filter((item): item is string => typeof item === "string")
        : [];
    } catch {
      return [];
    }
  });
  const [assistantQuestion, setAssistantQuestion] = useState<string | null>(null);
  const [gateShown, setGateShown] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [welcomeShown, setWelcomeShown] = useState(false);
  const [online, setOnline] = useState(() => navigator.onLine);
  const mainRef = useRef<HTMLElement>(null);
  const moreRef = useRef<HTMLDivElement>(null);
  const firstViewRef = useRef(true);
  const pendingViewRef = useRef<View | null>(null);
  const userRef = useRef<UserProfile | null>(null);
  useEffect(() => {
    userRef.current = user;
  }, [user]);

  const navigate = useCallback((next: View, nextTicker?: string | null) => {
    const hash = hashForView(next, nextTicker);
    if (window.location.hash !== hash) {
      window.location.hash = hash;
    }
    setView(next);
  }, []);

  const goTo = useCallback(
    (next: View) => {
      setMoreOpen(false);
      setPaletteOpen(false);
      if (GATED_VIEWS.includes(next) && !userRef.current) {
        pendingViewRef.current = next;
        setGateShown(true);
        navigate("login");
        return;
      }
      if (next === "company" && !ticker) {
        setNotice(t("app.viewNeedsCompany"));
        navigate("search");
        return;
      }
      if (next !== "assistant") {
        setAssistantQuestion(null);
      }
      setGateShown(false);
      setNotice(null);
      navigate(next, next === "company" ? ticker : null);
    },
    [navigate, t, ticker],
  );

  // Hash changes (back/forward, pasted link) drive the view.
  useEffect(() => {
    const onHashChange = () => {
      const route = parseHash(window.location.hash);
      if (route.ticker) setTicker(route.ticker);
      if (GATED_VIEWS.includes(route.view) && !userRef.current) {
        pendingViewRef.current = route.view;
        setGateShown(true);
        setView("login");
        return;
      }
      setView(route.view);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  // Command palette shortcut + Escape closes the BottomNav overflow menu.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      } else if (event.key === "Escape") {
        setMoreOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (!moreOpen) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (target && moreRef.current && !moreRef.current.contains(target)) {
        setMoreOpen(false);
      }
    };
    window.addEventListener("pointerdown", onPointerDown);
    return () => window.removeEventListener("pointerdown", onPointerDown);
  }, [moreOpen]);

  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  // An expired session (401 from a non-auth request) clears the user and
  // routes to login with the gate message — only when signed in.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!userRef.current) {
        return;
      }
      setUser(null);
      setTicker(null);
      setGateShown(true);
      navigate("login");
    });
    return () => setUnauthorizedHandler(null);
  }, [navigate]);

  useEffect(() => {
    applyTheme(theme);
    storePreference("siftly-theme", theme);
  }, [theme]);

  const firstLanguageRef = useRef(true);
  useEffect(() => {
    document.documentElement.dir = getTextDirection(activeLanguage);
    document.documentElement.lang = activeLanguage;
    // Do not persist the initial language: it would overwrite a saved
    // account preference before session hydration reads it.
    if (firstLanguageRef.current) {
      firstLanguageRef.current = false;
      return;
    }
    storePreference("siftly-language", activeLanguage);
  }, [activeLanguage]);

  useEffect(() => {
    storePreference("siftly-watchlist", JSON.stringify(watchlist));
  }, [watchlist]);

  // Hydrate the session on startup; a saved language preference (device
  // first, then the account preference) applies on reload.
  useEffect(() => {
    const savedLanguage = storedPreference("siftly-language");
    if (savedLanguage === "ur" || savedLanguage === "en") {
      void i18n.changeLanguage(savedLanguage);
    }
    let active = true;
    void (async () => {
      try {
        const loaded = await fetchCurrentUser();
        if (!active || !loaded) {
          return;
        }
        setUser(loaded);
        if (!savedLanguage && loaded.language_preference) {
          await i18n.changeLanguage(loaded.language_preference);
        }
      } catch {
        // Unauthenticated visitors stay signed out; public views stay open.
      }
    })();
    return () => {
      active = false;
    };
    // Session hydration runs once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const titleKey = VIEW_TITLE_KEYS[view];
    document.title = titleKey ? `${t("brand.name")} — ${t(titleKey)}` : t("brand.name");
  }, [view, t]);

  // Focus moves to the main landmark on every view change.
  useEffect(() => {
    if (firstViewRef.current) {
      firstViewRef.current = false;
      return;
    }
    mainRef.current?.focus();
  }, [view]);

  const handleUserChange = useCallback(
    (nextUser: UserProfile | null) => {
      // Sync the ref before any navigate(): the hashchange gate reads
      // userRef, and the effect that mirrors state runs too late — a
      // just-signed-in user was bounced back to login with the gate.
      userRef.current = nextUser;
      setUser(nextUser);
      if (nextUser) {
        setGateShown(false);
        const pending = pendingViewRef.current;
        pendingViewRef.current = null;
        if (pending) {
          navigate(pending);
        }
      }
    },
    [navigate],
  );

  const handleSignedIn = useCallback(
    (nextUser: UserProfile) => {
      const hadPending = pendingViewRef.current !== null;
      handleUserChange(nextUser);
      if (!hadPending) {
        navigate(isOnboardingDone() ? "market" : "onboarding");
      }
    },
    [handleUserChange, navigate],
  );

  const handleSignOut = useCallback(() => {
    void logoutAccount().finally(() => {
      userRef.current = null;
      setUser(null);
      setTicker(null);
      setNotice(null);
      navigate("landing");
    });
  }, [navigate]);

  const selectCompany = useCallback(
    (nextTicker: string) => {
      setTicker(nextTicker);
      setNotice(null);
      if (!userRef.current) {
        pendingViewRef.current = "company";
        setGateShown(true);
        navigate("login");
        return;
      }
      navigate("company", nextTicker);
    },
    [navigate],
  );

  const noteCompany = useCallback((nextTicker: string) => {
    setTicker(nextTicker);
  }, []);

  const openAssistant = useCallback(
    (nextTicker: string) => {
      setTicker(nextTicker);
      navigate("assistant");
    },
    [navigate],
  );

  const askQuestion = useCallback(
    (question: string) => {
      setAssistantQuestion(question);
      if (!userRef.current) {
        pendingViewRef.current = "assistant";
        setGateShown(true);
        navigate("login");
        return;
      }
      navigate("assistant");
    },
    [navigate],
  );

  const toggleWatchlist = useCallback((nextTicker: string) => {
    setWatchlist((prev) =>
      prev.includes(nextTicker)
        ? prev.filter((held) => held !== nextTicker)
        : [...prev, nextTicker],
    );
  }, []);

  const isAuthView = AUTH_VIEWS.includes(view);
  const isLanding = view === "landing";

  const screen = (
    <ErrorBoundary key={view} onNavigate={goTo}>
      <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
        {view === "landing" ? <LandingPage user={user} onNavigate={goTo} /> : null}
        {view === "market" ? (
          <>
            {welcomeShown ? (
              <div className="panel stack" role="status" style={{ marginBottom: 16 }}>
                <h2>{t("onboarding.welcomeHeading")}</h2>
                <p className="muted">{t("onboarding.welcomeBody")}</p>
                <button type="button" className="btn-ghost" onClick={() => setWelcomeShown(false)}>
                  {t("company.closeModal")}
                </button>
              </div>
            ) : null}
            <MarketScreen />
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
        {view === "admin" ? <AdminScreen /> : null}
        {view === "onboarding" ? (
          <OnboardingScreen
            watchlist={watchlist}
            onToggleWatchlist={toggleWatchlist}
            onFinish={() => {
              setWelcomeShown(true);
              navigate("market");
            }}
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
            onThemeChange={setTheme}
            onRemoveWatchlist={toggleWatchlist}
            onUserUpdated={handleUserChange}
            onSignedOut={() => {
              userRef.current = null;
              setUser(null);
              setTicker(null);
              navigate("landing");
            }}
            onNavigate={goTo}
          />
        ) : null}
        {view === "not-found" ? <NotFoundPage onNavigate={goTo} /> : null}
        {view === "error" ? <ErrorPage onNavigate={goTo} /> : null}
        {view === "maintenance" ? <MaintenancePage onNavigate={goTo} /> : null}
      </Suspense>
    </ErrorBoundary>
  );

  return (
    <div className="app-shell">
      <a
        href="#main-content"
        className="skip-link"
        onClick={(event) => {
          event.preventDefault();
          mainRef.current?.focus();
        }}
      >
        {t("app.skipToContent")}
      </a>
      {isLanding ? null : <TickerTape />}
      {isLanding || isAuthView ? (
        <>
          {isLanding ? (
            <>
              <Topbar
                theme={theme}
                onToggleTheme={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
                onOpenPalette={() => setPaletteOpen(true)}
                onNavigate={goTo}
                showBrand
                landing
                user={user}
              />
              <TickerTape />
            </>
          ) : null}
          {isAuthView ? (
            <main id="main-content" ref={mainRef} tabIndex={-1}>
              {online ? null : <OfflineBanner message={t("common.offline")} />}
              <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
                <AuthSplitScreen
                  key={view}
                  view={view}
                  gateShown={gateShown}
                  onNavigate={goTo}
                  onSignedIn={handleSignedIn}
                />
              </Suspense>
            </main>
          ) : (
            <main id="main-content" className="app-main" ref={mainRef} tabIndex={-1}>
              {online ? null : <OfflineBanner message={t("common.offline")} />}
              {screen}
            </main>
          )}
          <AppFooter onNavigate={goTo} />
        </>
      ) : (
        <div className="shell-body">
          <Sidebar
            view={view}
            user={user}
            watchlist={watchlist}
            onNavigate={goTo}
            onSelectCompany={selectCompany}
          />
          <div className="shell-main">
            <Topbar
              theme={theme}
              onToggleTheme={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
              onOpenPalette={() => setPaletteOpen(true)}
              onNavigate={goTo}
              showBrand
            />
            <main id="main-content" className="app-main" ref={mainRef} tabIndex={-1}>
              {online ? null : <OfflineBanner message={t("common.offline")} />}
              {view === "search" && notice ? <p role="status">{notice}</p> : null}
              {screen}
            </main>
            <AppFooter onNavigate={goTo} />
          </div>
        </div>
      )}

      <nav aria-label={t("nav.bottomNavigation")} className="bottom-nav">
        {BOTTOM_NAV.map((item) => (
          <button
            key={item.view}
            type="button"
            aria-current={view === item.view ? "page" : undefined}
            onClick={() => goTo(item.view)}
          >
            <Icon name={item.icon} size={20} /> {t(item.labelKey)}
          </button>
        ))}
        <div className="bottom-nav-more" ref={moreRef}>
          <button
            type="button"
            aria-haspopup="menu"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen((open) => !open)}
          >
            <Icon name="menu" size={20} /> {t("nav.more")}
          </button>
          {moreOpen ? (
            <div role="menu" aria-label={t("nav.more")} className="bottom-nav-more-menu">
              {MORE_NAV.map((item) => (
                <button
                  key={item.view}
                  type="button"
                  role="menuitem"
                  onClick={() => goTo(item.view)}
                >
                  {t(item.labelKey)}
                </button>
              ))}
              {user ? (
                <button type="button" role="menuitem" onClick={handleSignOut}>
                  {t("auth.signOut")}
                </button>
              ) : (
                <button type="button" role="menuitem" onClick={() => goTo("login")}>
                  {t("auth.signIn")}
                </button>
              )}
            </div>
          ) : null}
        </div>
      </nav>

      {paletteOpen ? (
        <CommandPalette
          onClose={() => setPaletteOpen(false)}
          onNavigate={goTo}
          onSelectCompany={selectCompany}
          onAsk={askQuestion}
        />
      ) : null}
    </div>
  );
}
