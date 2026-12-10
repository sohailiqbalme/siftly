import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection, normalizeLanguage } from "@siftly/i18n";
import { Icon } from "./components/Icon";
import { OfflineBanner } from "./components/ScreenStates";
import {
  fetchCurrentUser,
  logoutAccount,
  setUnauthorizedHandler,
  type UserProfile,
} from "./api/client";

// Every screen loads on demand (M-P3-11): the initial bundle carries the
// shell only, and each screen arrives as its own chunk when first opened.
const AssistantChatScreen = lazy(() =>
  import("./features/assistant/AssistantChatScreen").then((m) => ({
    default: m.AssistantChatScreen,
  })),
);
const AuthWorkspace = lazy(() =>
  import("./features/auth/AuthWorkspace").then((m) => ({ default: m.AuthWorkspace })),
);
const CompanyReportScreen = lazy(() =>
  import("./features/company/CompanyReportScreen").then((m) => ({
    default: m.CompanyReportScreen,
  })),
);
const CoverPage = lazy(() =>
  import("./features/cover/CoverPage").then((m) => ({ default: m.CoverPage })),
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
const SavedScreen = lazy(() =>
  import("./features/saved/SavedScreen").then((m) => ({ default: m.SavedScreen })),
);
const SearchScreen = lazy(() =>
  import("./features/search/SearchScreen").then((m) => ({ default: m.SearchScreen })),
);
const SourcesScreen = lazy(() =>
  import("./features/sources/SourcesScreen").then((m) => ({ default: m.SourcesScreen })),
);

type View =
  | "cover"
  | "market"
  | "peers"
  | "company"
  | "assistant"
  | "sources"
  | "saved"
  | "docs"
  | "search"
  | "account";

/** Deep analysis needs a login (FR-19.9). Market, Peers, Sources, Docs
 * and the Cover stay public. */
const GATED_VIEWS: View[] = ["company", "assistant", "saved", "search"];

const VIEW_TITLE_KEYS: Record<View, string | null> = {
  cover: null,
  market: "nav.market",
  peers: "nav.peers",
  company: "nav.company",
  assistant: "nav.assistant",
  sources: "nav.sources",
  saved: "nav.saved",
  docs: "nav.docs",
  search: "nav.search",
  account: "auth.accountAccess",
};

const NAV_VIEWS: {
  view: View;
  icon: "chart" | "table" | "document" | "microphone" | "database" | "book";
  labelKey: string;
}[] = [
  { view: "market", icon: "chart", labelKey: "nav.market" },
  { view: "peers", icon: "table", labelKey: "nav.peers" },
  { view: "company", icon: "document", labelKey: "nav.company" },
  { view: "assistant", icon: "microphone", labelKey: "nav.assistant" },
  { view: "sources", icon: "database", labelKey: "nav.sources" },
  { view: "docs", icon: "book", labelKey: "nav.docs" },
];

/** At 360px the navigation becomes a bottom bar (brief section 8,
 * spec V3-08): the first four destinations plus More, which opens the
 * remaining ones (Sources, Docs, Search, Saved, Account). The top pill
 * nav stays for wide viewports. */
const BOTTOM_NAV_VIEWS = NAV_VIEWS.slice(0, 4);

/** App shell (v3): the cover page is the default view; Market, Peers,
 * Sources and Docs are public; Company, Assistant, Saved and Search need
 * a login and show a clear message instead when signed out. The footer
 * notice shows on every page. */
export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const [view, setView] = useState<View>("cover");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [ticker, setTicker] = useState<string | null>(null);
  const [watchlist, setWatchlist] = useState<string[]>([]);
  const [assistantQuestion, setAssistantQuestion] = useState<string | null>(null);
  const [gateShown, setGateShown] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [accountTab, setAccountTab] = useState<"login" | "register">("login");
  const [notice, setNotice] = useState<string | null>(null);
  const [online, setOnline] = useState(() => navigator.onLine);
  const mainRef = useRef<HTMLElement>(null);
  const firstViewRef = useRef(true);

  // One offline banner for the whole shell, not one per screen.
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
  // routes to the account view with the gate message. Only when a user is
  // signed in: an anonymous visitor browsing a public screen has no
  // session to expire, and a 401 there is that screen's own error state.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!user) {
        return;
      }
      setUser(null);
      setTicker(null);
      setGateShown(true);
      setView("account");
    });
    return () => setUnauthorizedHandler(null);
  }, [user]);

  useEffect(() => {
    document.documentElement.dir = getTextDirection(activeLanguage);
    document.documentElement.lang = activeLanguage;
  }, [activeLanguage]);

  // Hydrate the session on startup so the cover call-to-action and the
  // login gates see the signed-in user without opening the account view,
  // and a saved language preference applies on reload.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await fetchCurrentUser();
        if (!active || !loaded) {
          return;
        }
        setUser(loaded);
        if (loaded.language_preference) {
          await i18n.changeLanguage(loaded.language_preference);
        }
      } catch {
        // Unauthenticated visitors stay signed out; the cover stays public.
      }
    })();
    return () => {
      active = false;
    };
  }, [i18n]);

  // One title per view (the cover keeps the plain app title).
  useEffect(() => {
    const titleKey = VIEW_TITLE_KEYS[view];
    document.title = titleKey ? `${t("app.title")} — ${t(titleKey)}` : t("app.title");
  }, [view, t]);

  // Focus moves to the main landmark on every view change so keyboard and
  // screen-reader users land on the new screen. The first render is
  // skipped so loading the page does not steal focus.
  useEffect(() => {
    if (firstViewRef.current) {
      firstViewRef.current = false;
      return;
    }
    mainRef.current?.focus();
  }, [view]);

  const switchLanguage = () => {
    const nextLanguage = activeLanguage === "en" ? "ur" : "en";
    document.documentElement.dir = getTextDirection(nextLanguage);
    document.documentElement.lang = nextLanguage;
    void i18n.changeLanguage(nextLanguage);
  };

  const goTo = (next: View) => {
    setMenuOpen(false);
    setMoreOpen(false);
    if (GATED_VIEWS.includes(next) && !user) {
      setGateShown(true);
      setAccountTab("login");
      setView("account");
      return;
    }
    if (next === "company" && !ticker) {
      setNotice(t("app.viewNeedsCompany"));
      setView("search");
      return;
    }
    if (next !== "assistant") {
      setAssistantQuestion(null);
    }
    setGateShown(false);
    setNotice(null);
    setView(next);
  };

  const goToAccount = (tab: "login" | "register") => {
    setMenuOpen(false);
    setMoreOpen(false);
    setAccountTab(tab);
    setGateShown(false);
    setNotice(null);
    setView("account");
  };

  const handleUserChange = useCallback((nextUser: UserProfile | null) => {
    setUser(nextUser);
    if (nextUser) setGateShown(false);
  }, []);

  const handleSignOut = () => {
    setMenuOpen(false);
    setMoreOpen(false);
    void logoutAccount().finally(() => {
      setUser(null);
      setTicker(null);
      setNotice(null);
      setView("cover");
    });
  };

  const selectCompany = (nextTicker: string) => {
    setTicker(nextTicker);
    setNotice(null);
    setView("company");
  };

  // The Peers screen reports the company it is showing so the Company pill
  // has a ticker, but reporting must never navigate away from Peers.
  const noteCompany = (nextTicker: string) => {
    setTicker(nextTicker);
  };

  const openAssistant = (nextTicker: string) => {
    setTicker(nextTicker);
    setView("assistant");
  };

  const askQuestion = (question: string) => {
    setAssistantQuestion(question);
    setView("assistant");
  };

  const toggleWatchlist = (nextTicker: string) => {
    setWatchlist((prev) =>
      prev.includes(nextTicker)
        ? prev.filter((held) => held !== nextTicker)
        : [...prev, nextTicker],
    );
  };

  return (
    <>
      <a href="#main-content" className="skip-link">
        {t("app.skipToContent")}
      </a>
      <main id="main-content" ref={mainRef} tabIndex={-1}>
        <header>
          <h1>{t("app.title")}</h1>
          <p>{t("app.subtitle")}</p>
          <div className="row">
            <button type="button" onClick={switchLanguage}>
              {t("app.switchLanguage")}
            </button>
            <button type="button" aria-label={t("nav.search")} onClick={() => goTo("search")}>
              <Icon name="search" />
            </button>
            {user ? (
              <div>
                <button
                  type="button"
                  aria-haspopup="menu"
                  aria-expanded={menuOpen}
                  onClick={() => setMenuOpen((open) => !open)}
                >
                  {user.name}
                </button>
                {menuOpen ? (
                  <div role="menu" aria-label={t("nav.account")}>
                    <button type="button" role="menuitem" onClick={() => goToAccount("login")}>
                      {t("nav.profile")}
                    </button>
                    <button type="button" role="menuitem" onClick={() => goTo("saved")}>
                      {t("saved.heading")}
                    </button>
                    <button type="button" role="menuitem" onClick={handleSignOut}>
                      {t("auth.signOut")}
                    </button>
                  </div>
                ) : null}
              </div>
            ) : (
              <button type="button" onClick={() => goToAccount("login")}>
                {t("auth.signIn")}
              </button>
            )}
          </div>
          <nav aria-label={t("nav.mainNavigation")}>
            <div className="pill-row">
              {NAV_VIEWS.map((item) => (
                <button
                  key={item.view}
                  type="button"
                  className="pill"
                  aria-pressed={view === item.view}
                  aria-current={view === item.view ? "page" : undefined}
                  onClick={() => goTo(item.view)}
                >
                  <Icon name={item.icon} /> {t(item.labelKey)}
                </button>
              ))}
            </div>
          </nav>
        </header>

        {online ? null : <OfflineBanner message={t("common.offline")} />}

        {view === "search" && notice ? <p role="status">{notice}</p> : null}

        {/* Screens arrive as their own chunks (M-P3-11); the fallback is
          the existing translated loading text. */}
        <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
          {view === "cover" ? (
            <CoverPage
              user={user}
              onGoToLogin={() => goToAccount("login")}
              onGoToRegister={() => goToAccount("register")}
              onGoToSearch={() => goTo("search")}
              onGoToDocs={() => goTo("docs")}
            />
          ) : null}
          {view === "market" ? <MarketScreen /> : null}
          {view === "peers" ? (
            <PeersScreen
              watchlist={watchlist}
              onToggleWatchlist={toggleWatchlist}
              onAskQuestion={askQuestion}
              onSelectCompany={noteCompany}
            />
          ) : null}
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
            <SavedScreen onBrowseCompanies={() => goTo("search")} onOpenLive={selectCompany} />
          ) : null}
          {view === "docs" ? <DocsScreen onBack={() => goTo("cover")} /> : null}
          {view === "search" ? <SearchScreen onSelectCompany={selectCompany} /> : null}
          {view === "account" ? (
            <>
              {gateShown ? (
                <p role="alert">
                  <strong>{t("gate.title")}</strong> — {t("gate.message")}
                </p>
              ) : null}
              <AuthWorkspace
                key={accountTab}
                initialTab={accountTab}
                onUserChange={handleUserChange}
              />
            </>
          ) : null}
        </Suspense>

        <footer>
          <p className="muted small">{t("app.educationalNotice")}</p>
        </footer>
      </main>

      <nav aria-label={t("nav.bottomNavigation")} className="bottom-nav">
        {BOTTOM_NAV_VIEWS.map((item) => (
          <button
            key={item.view}
            type="button"
            aria-pressed={view === item.view}
            aria-current={view === item.view ? "page" : undefined}
            onClick={() => goTo(item.view)}
          >
            <Icon name={item.icon} /> {t(item.labelKey)}
          </button>
        ))}
        <div className="bottom-nav-more">
          <button
            type="button"
            aria-haspopup="menu"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen((open) => !open)}
          >
            {t("nav.more")}
          </button>
          {moreOpen ? (
            <div role="menu" aria-label={t("nav.more")} className="bottom-nav-more-menu">
              <button type="button" role="menuitem" onClick={() => goTo("sources")}>
                {t("nav.sources")}
              </button>
              <button type="button" role="menuitem" onClick={() => goTo("docs")}>
                {t("nav.docs")}
              </button>
              <button type="button" role="menuitem" onClick={() => goTo("search")}>
                {t("nav.search")}
              </button>
              <button type="button" role="menuitem" onClick={() => goTo("saved")}>
                {t("nav.saved")}
              </button>
              <button type="button" role="menuitem" onClick={() => goToAccount("login")}>
                {t("nav.account")}
              </button>
            </div>
          ) : null}
        </div>
      </nav>
    </>
  );
}
