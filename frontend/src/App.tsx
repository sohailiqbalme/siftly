import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection, normalizeLanguage } from "@siftly/i18n";
import { applyTheme } from "./theme/applyTheme";
import type { ThemeMode } from "./theme/tokens";
import { OfflineBanner } from "./components/ScreenStates";
import {
  fetchCurrentUser,
  logoutAccount,
  setUnauthorizedHandler,
  type UserProfile,
} from "./api/client";
import { AppFooter } from "./features/shell/AppFooter";
import { AppScreen } from "./features/shell/AppScreen";
import { BottomNav } from "./features/shell/BottomNav";
import { CommandPalette } from "./features/shell/CommandPalette";
import { SiteHeader } from "./features/shell/SiteHeader";
import { TickerTape } from "./features/shell/TickerTape";
import { AuthSplitScreen } from "./features/shell/lazyScreens";
import {
  AUTH_VIEWS,
  GATED_VIEWS,
  VIEW_TITLE_KEYS,
  hashForView,
  parseHash,
  type View,
} from "./features/shell/views";
import { isOnboardingDone } from "./features/settings/preferences";
import {
  consumeAllowedNavigation,
  historyIndexOf,
  isNavigationGuarded,
  noteHistoryIndex,
  requestNavigation,
} from "./features/shell/navigationGuard";

type PendingDestination = { view: View; param: string | null };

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
 * Siftly FE-06 App Shell:
 * - Obsidian & lime dark default unless an explicit preference was saved
 * - Unified floating .site-shell with two-tier SiteHeader, scrollable data strip,
 *   central router + dirty-draft guard, compact/marketing footer, and optional
 *   signed-in phone bottom bar. Never restores the permanent black sidebar.
 */
export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const [theme, setTheme] = useState<ThemeMode>(() =>
    storedPreference("siftly-theme") === "light" ? "light" : "dark",
  );
  const initialRoute = parseHash(window.location.hash);
  const [view, setView] = useState<View>(initialRoute.view);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [ticker, setTicker] = useState<string | null>(
    initialRoute.view === "workspace" ? null : initialRoute.ticker,
  );
  const [surfaceSlug, setSurfaceSlug] = useState<string | null>(
    initialRoute.view === "workspace" ? initialRoute.ticker : null,
  );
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
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [welcomeShown, setWelcomeShown] = useState(false);
  const [online, setOnline] = useState(() => navigator.onLine);
  const mainRef = useRef<HTMLElement>(null);
  const shortcutsCloseRef = useRef<HTMLButtonElement>(null);
  const shortcutsReturnFocusRef = useRef<HTMLElement | null>(null);
  const moreRef = useRef<HTMLDivElement>(null);
  const firstViewRef = useRef(true);
  const pendingViewRef = useRef<PendingDestination | null>(null);
  const userRef = useRef<UserProfile | null>(null);
  const viewRef = useRef<View>(initialRoute.view);
  const surfaceSlugRef = useRef<string | null>(
    initialRoute.view === "workspace" ? initialRoute.ticker : null,
  );
  const lastHashRef = useRef(window.location.hash);
  const historyIndexRef = useRef(0);

  useEffect(() => {
    const existing = historyIndexOf(window.history.state);
    if (existing === null) {
      window.history.replaceState({ siftlyIdx: 0 }, "", window.location.hash || "#/");
    } else {
      historyIndexRef.current = existing;
    }
    noteHistoryIndex(historyIndexRef.current);
  }, []);

  useEffect(() => {
    userRef.current = user;
  }, [user]);
  useEffect(() => {
    viewRef.current = view;
  }, [view]);
  useEffect(() => {
    surfaceSlugRef.current = surfaceSlug;
  }, [surfaceSlug]);

  const navigate = useCallback(
    (
      next: View,
      nextParam?: string | null,
      force = false,
      staged?: () => void,
      replace = false,
    ) => {
      setPaletteOpen(false);
      setShortcutsOpen(false);
      setMoreOpen(false);
      const hash = hashForView(next, nextParam);
      const proceed = () => {
        staged?.();
        lastHashRef.current = hash;
        if (window.location.hash !== hash) {
          if (replace) {
            window.history.replaceState({ siftlyIdx: historyIndexRef.current }, "", hash);
          } else {
            window.location.hash = hash;
            historyIndexRef.current += 1;
            window.history.replaceState({ siftlyIdx: historyIndexRef.current }, "", hash);
          }
          noteHistoryIndex(historyIndexRef.current);
        }
        if (next === "workspace") {
          setSurfaceSlug(nextParam ?? null);
        } else if (next === "company" && nextParam) {
          setTicker(nextParam);
        }
        viewRef.current = next;
        setView(next);
      };
      if (!force && hash !== window.location.hash && requestNavigation(hash, proceed)) {
        return;
      }
      proceed();
    },
    [],
  );

  const goTo = useCallback(
    (next: View) => {
      setMoreOpen(false);
      setPaletteOpen(false);
      if (GATED_VIEWS.includes(next) && !userRef.current) {
        navigate("login", null, false, () => {
          pendingViewRef.current = {
            view: next,
            param: next === "company" ? ticker : null,
          };
          setGateShown(true);
          if (next !== "assistant") setAssistantQuestion(null);
          setNotice(null);
        });
        return;
      }
      if (next === "company" && !ticker) {
        navigate("search", null, false, () => {
          setNotice(t("app.viewNeedsCompany"));
          setGateShown(false);
        });
        return;
      }
      navigate(next, next === "company" ? ticker : null, false, () => {
        if (next !== "assistant") {
          setAssistantQuestion(null);
        }
        if (!AUTH_VIEWS.includes(next)) {
          pendingViewRef.current = null;
          setGateShown(false);
        } else if (next === "login" && viewRef.current === "workspace" && surfaceSlugRef.current) {
          pendingViewRef.current = { view: "workspace", param: surfaceSlugRef.current };
        }
        setNotice(null);
      });
    },
    [navigate, t, ticker],
  );

  useEffect(() => {
    const onHashChange = (event: HashChangeEvent) => {
      const eventHash = event.newURL ? new URL(event.newURL).hash : window.location.hash;
      if (eventHash !== window.location.hash || eventHash === lastHashRef.current) {
        consumeAllowedNavigation(eventHash);
        return;
      }
      setPaletteOpen(false);
      setShortcutsOpen(false);
      setMoreOpen(false);
      if (isNavigationGuarded() && !consumeAllowedNavigation(window.location.hash)) {
        return;
      }
      lastHashRef.current = eventHash;
      const entryIndex = historyIndexOf(window.history.state);
      if (entryIndex === null) {
        historyIndexRef.current += 1;
        window.history.replaceState({ siftlyIdx: historyIndexRef.current }, "", eventHash);
      } else {
        historyIndexRef.current = entryIndex;
      }
      noteHistoryIndex(historyIndexRef.current);
      const route = parseHash(window.location.hash);
      if (route.view === "workspace") setSurfaceSlug(route.ticker);
      else if (route.ticker) setTicker(route.ticker);
      if (GATED_VIEWS.includes(route.view) && !userRef.current) {
        pendingViewRef.current = { view: route.view, param: route.ticker };
        setGateShown(true);
        viewRef.current = "login";
        setView("login");
        return;
      }
      if (!AUTH_VIEWS.includes(route.view)) {
        pendingViewRef.current = null;
        setGateShown(false);
      }
      viewRef.current = route.view;
      setView(route.view);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  // Global keyboard shortcuts: Ctrl/Cmd+K or "/" opens search, "?" opens shortcuts, Esc closes
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        target !== null &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setShortcutsOpen(false);
        setPaletteOpen((open) => !open);
      } else if (
        event.key === "/" &&
        !event.metaKey &&
        !event.ctrlKey &&
        !event.altKey &&
        !typing
      ) {
        event.preventDefault();
        setShortcutsOpen(false);
        setPaletteOpen(true);
      } else if (event.key === "Escape") {
        setMoreOpen(false);
        setShortcutsOpen(false);
      } else if (
        event.key === "?" &&
        !event.metaKey &&
        !event.ctrlKey &&
        !event.altKey &&
        !typing
      ) {
        event.preventDefault();
        shortcutsReturnFocusRef.current =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
        setPaletteOpen(false);
        setShortcutsOpen(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (shortcutsOpen) {
      shortcutsCloseRef.current?.focus();
    } else if (shortcutsReturnFocusRef.current?.isConnected) {
      shortcutsReturnFocusRef.current.focus();
      shortcutsReturnFocusRef.current = null;
    }
  }, [shortcutsOpen]);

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

  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!userRef.current) {
        return;
      }
      userRef.current = null;
      setUser(null);
      setTicker(null);
      setSurfaceSlug(null);
      setAssistantQuestion(null);
      pendingViewRef.current = null;
      setGateShown(true);
      navigate("login", null, true);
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
    if (firstLanguageRef.current) {
      firstLanguageRef.current = false;
      return;
    }
    storePreference("siftly-language", activeLanguage);
  }, [activeLanguage]);

  useEffect(() => {
    storePreference("siftly-watchlist", JSON.stringify(watchlist));
  }, [watchlist]);

  useEffect(() => {
    const savedLanguage = storedPreference("siftly-language");
    if (savedLanguage === "ur" || savedLanguage === "en") {
      void i18n.changeLanguage(savedLanguage);
    }
    let active = true;
    void (async () => {
      let loaded: UserProfile | null = null;
      try {
        loaded = await fetchCurrentUser();
      } catch {
        // Public views stay accessible while signed out.
      }
      if (!active) {
        return;
      }
      if (loaded) {
        userRef.current = loaded;
        setUser(loaded);
        if (!savedLanguage && loaded.language_preference) {
          await i18n.changeLanguage(loaded.language_preference);
        }
        const pending = pendingViewRef.current;
        if (pending && viewRef.current === "login") {
          pendingViewRef.current = null;
          setGateShown(false);
          navigate(pending.view, pending.param);
        }
        return;
      }
      if (GATED_VIEWS.includes(viewRef.current)) {
        const destination = viewRef.current;
        navigate(
          "login",
          null,
          false,
          () => {
            pendingViewRef.current = {
              view: destination,
              param: destination === "company" ? initialRoute.ticker : null,
            };
            setGateShown(true);
          },
          true,
        );
      }
    })();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const titleKey = VIEW_TITLE_KEYS[view];
    document.title = titleKey ? `${t("brand.name")} — ${t(titleKey)}` : t("brand.name");
  }, [view, t]);

  useEffect(() => {
    if (firstViewRef.current) {
      firstViewRef.current = false;
      return;
    }
    mainRef.current?.focus();
  }, [view]);

  const handleUserChange = useCallback(
    (nextUser: UserProfile | null) => {
      userRef.current = nextUser;
      setUser(nextUser);
      if (nextUser) {
        setGateShown(false);
        const pending = pendingViewRef.current;
        pendingViewRef.current = null;
        if (pending) {
          navigate(pending.view, pending.param);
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
      setSurfaceSlug(null);
      setAssistantQuestion(null);
      pendingViewRef.current = null;
      setGateShown(false);
      setNotice(null);
      navigate("landing", null, true);
    });
  }, [navigate]);

  const selectCompany = useCallback(
    (nextTicker: string) => {
      if (!userRef.current) {
        navigate("login", null, false, () => {
          setTicker(nextTicker);
          setNotice(null);
          pendingViewRef.current = { view: "company", param: nextTicker };
          setGateShown(true);
        });
        return;
      }
      navigate("company", nextTicker, false, () => setNotice(null));
    },
    [navigate],
  );

  const noteCompany = useCallback((nextTicker: string) => {
    setTicker(nextTicker);
  }, []);

  const openAssistant = useCallback(
    (nextTicker: string) => {
      if (!userRef.current) {
        navigate("login", null, false, () => {
          setTicker(nextTicker);
          pendingViewRef.current = { view: "assistant", param: null };
          setGateShown(true);
        });
        return;
      }
      navigate("assistant", null, false, () => setTicker(nextTicker));
    },
    [navigate],
  );

  const askQuestion = useCallback(
    (question: string) => {
      if (!userRef.current) {
        navigate("login", null, false, () => {
          setAssistantQuestion(question);
          pendingViewRef.current = { view: "assistant", param: null };
          setGateShown(true);
        });
        return;
      }
      navigate("assistant", null, false, () => setAssistantQuestion(question));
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

  const openSurface = useCallback(
    (slug: string) => {
      if (!userRef.current && slug) {
        // Public workspace surfaces open directly; restricted/user surfaces gate cleanly
        navigate("workspace", slug);
        return;
      }
      navigate("workspace", slug || null);
    },
    [navigate],
  );

  const isAuthView = AUTH_VIEWS.includes(view);
  const isLanding = view === "landing";

  const screen = (
    <AppScreen
      view={view}
      user={user}
      ticker={ticker}
      watchlist={watchlist}
      assistantQuestion={assistantQuestion}
      welcomeShown={welcomeShown}
      theme={theme}
      goTo={goTo}
      selectCompany={selectCompany}
      noteCompany={noteCompany}
      openAssistant={openAssistant}
      askQuestion={askQuestion}
      toggleWatchlist={toggleWatchlist}
      handleUserChange={handleUserChange}
      onThemeChange={setTheme}
      onDismissWelcome={() => setWelcomeShown(false)}
      onOnboardingFinish={() => {
        setWelcomeShown(true);
        navigate("market");
      }}
      surfaceSlug={surfaceSlug}
      onOpenSurface={openSurface}
      onSettingsSignedOut={() => {
        userRef.current = null;
        setUser(null);
        setTicker(null);
        setSurfaceSlug(null);
        setAssistantQuestion(null);
        pendingViewRef.current = null;
        setGateShown(false);
        navigate("landing", null, true);
      }}
    />
  );

  return (
    <div className="site-shell-outer">
      <div className="site-shell">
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

        <SiteHeader
          view={view}
          theme={theme}
          user={user}
          watchlistCount={watchlist.length}
          onToggleTheme={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
          onOpenPalette={() => setPaletteOpen(true)}
          onNavigate={goTo}
          onOpenSurface={openSurface}
          onSignOut={handleSignOut}
        />

        {isAuthView ? null : <TickerTape onSelectCompany={selectCompany} onNavigate={goTo} />}

        {isAuthView ? (
          <main id="main-content" ref={mainRef} tabIndex={-1} className="auth-main">
            {online ? null : <OfflineBanner message={t("common.offline")} />}
            {gateShown ? (
              <p role="alert" className="honest-note gate-alert">
                <strong>{t("gate.title")}</strong> — {t("gate.message")}
              </p>
            ) : null}
            <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
              <AuthSplitScreen
                key={view}
                view={view}
                gateShown={false}
                onNavigate={goTo}
                onSignedIn={handleSignedIn}
              />
            </Suspense>
          </main>
        ) : (
          <main
            id="main-content"
            className={isLanding ? "landing-main" : "app-main"}
            ref={mainRef}
            tabIndex={-1}
          >
            {online ? null : <OfflineBanner message={t("common.offline")} />}
            {view === "search" && notice ? (
              <p role="status" className="honest-note search-notice">
                {notice}
              </p>
            ) : null}
            {screen}
          </main>
        )}

        <AppFooter
          variant={isLanding ? "marketing" : "compact"}
          theme={theme}
          onToggleTheme={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
          onNavigate={goTo}
          onOpenSurface={openSurface}
          onExplore={() => setPaletteOpen(true)}
        />
      </div>

      {user ? (
        <BottomNav
          view={view}
          user={user}
          moreOpen={moreOpen}
          moreRef={moreRef}
          goTo={goTo}
          onToggleMore={() => setMoreOpen((open) => !open)}
          handleSignOut={handleSignOut}
        />
      ) : null}

      {shortcutsOpen ? (
        <div
          className="command-backdrop"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShortcutsOpen(false);
          }}
        >
          <div
            className="command-palette"
            role="dialog"
            aria-modal="true"
            aria-label={t("app.shortcutsHeading")}
          >
            <h2 className="screen-heading">{t("app.shortcutsHeading")}</h2>
            <ul className="stack">
              <li className="row-between">
                <span>{t("app.shortcutQuickSearch")}</span>
                <kbd>Ctrl/⌘ + K</kbd>
              </li>
              <li className="row-between">
                <span>{t("app.shortcutClose")}</span>
                <kbd>Esc</kbd>
              </li>
              <li className="row-between">
                <span>{t("app.shortcutHelp")}</span>
                <kbd>?</kbd>
              </li>
            </ul>
            <button
              type="button"
              className="primary-cta"
              ref={shortcutsCloseRef}
              onClick={() => setShortcutsOpen(false)}
            >
              {t("app.shortcutsClose")}
            </button>
          </div>
        </div>
      ) : null}

      {paletteOpen ? (
        <CommandPalette
          user={user}
          onClose={() => setPaletteOpen(false)}
          onNavigate={goTo}
          onOpenSurface={openSurface}
          onSelectCompany={selectCompany}
          onAsk={askQuestion}
        />
      ) : null}
    </div>
  );
}
