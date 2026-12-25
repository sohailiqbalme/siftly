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
import { Sidebar } from "./features/shell/Sidebar";
import { TickerTape } from "./features/shell/TickerTape";
import { Topbar } from "./features/shell/Topbar";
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
  allowNextNavigation,
  consumeAllowedNavigation,
  isNavigationGuarded,
  requestNavigation,
} from "./features/shell/navigationGuard";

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
 *
 * This component owns routing and session state only: the lazy screen
 * registry is features/shell/lazyScreens, view-to-screen mapping is
 * AppScreen, and the bottom navigation is BottomNav.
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
  const pendingViewRef = useRef<View | null>(null);
  const userRef = useRef<UserProfile | null>(null);
  const lastHashRef = useRef(window.location.hash);
  useEffect(() => {
    userRef.current = user;
  }, [user]);

  const navigate = useCallback((next: View, nextTicker?: string | null, force = false) => {
    // Any navigation decision closes overlays first, whichever entry
    // point asked (palette selection, footer, sidebar, sign-out).
    setPaletteOpen(false);
    setShortcutsOpen(false);
    setMoreOpen(false);
    const hash = hashForView(next, nextTicker);
    const proceed = () => {
      lastHashRef.current = hash;
      allowNextNavigation(hash);
      if (window.location.hash !== hash) {
        window.location.hash = hash;
      }
      setView(next);
    };
    // One decision before unmount: a dirty draft anywhere in the
    // current screen intercepts every entry point (footer, sidebar,
    // palette, bottom menu) until the user keeps editing or discards.
    // Mandatory sign-out/session expiry passes force and never waits.
    if (!force && hash !== window.location.hash && requestNavigation(hash, proceed)) {
      return;
    }
    proceed();
  }, []);

  const goTo = useCallback(
    (next: View) => {
      console.log("GOTO", next, !!userRef.current, window.location.hash);
      setMoreOpen(false);
      setPaletteOpen(false);
      if (GATED_VIEWS.includes(next) && !userRef.current) {
        pendingViewRef.current = next;
        setGateShown(true);
        navigate("login", null, true);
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
    const onHashChange = (event: HashChangeEvent) => {
      const eventHash = event.newURL ? new URL(event.newURL).hash : window.location.hash;
      if (eventHash !== window.location.hash || eventHash === lastHashRef.current) return;
      lastHashRef.current = eventHash;
      // Overlays never survive navigation: a palette left open across
      // a hash change would cover the new screen and intercept its
      // clicks until Escape.
      setPaletteOpen(false);
      setShortcutsOpen(false);
      setMoreOpen(false);
      // A dirty screen restores its own hash and asks first; do not
      // unmount it from here. An approved discard is allowed through.
      if (isNavigationGuarded() && !consumeAllowedNavigation(window.location.hash)) {
        return;
      }
      const route = parseHash(window.location.hash);
      if (route.view === "workspace") setSurfaceSlug(route.ticker);
      else if (route.ticker) setTicker(route.ticker);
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

  // Command palette shortcut, "?" opens the shortcuts sheet (never
  // while typing in a field), Escape closes the sheet and the
  // BottomNav overflow menu.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setShortcutsOpen(false);
        setPaletteOpen((open) => !open);
      } else if (event.key === "Escape") {
        setMoreOpen(false);
        setShortcutsOpen(false);
      } else if (event.key === "?" && !event.metaKey && !event.ctrlKey && !event.altKey) {
        const target = event.target as HTMLElement | null;
        const typing =
          target !== null &&
          (target.tagName === "INPUT" ||
            target.tagName === "TEXTAREA" ||
            target.tagName === "SELECT" ||
            target.isContentEditable);
        if (typing) return;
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

  // The shortcuts sheet takes focus when it opens and gives it back
  // to where the user was when it closes.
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
      navigate("landing", null, true);
    });
  }, [navigate]);

  const selectCompany = useCallback(
    (nextTicker: string) => {
      setTicker(nextTicker);
      setNotice(null);
      if (!userRef.current) {
        pendingViewRef.current = "company";
        setGateShown(true);
        navigate("login", null, true);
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
        navigate("login", null, true);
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
      onOpenSurface={(slug) => {
        setSurfaceSlug(slug || null);
        navigate("workspace", slug || null);
      }}
      onSettingsSignedOut={() => {
        userRef.current = null;
        setUser(null);
        setTicker(null);
        navigate("landing", null, true);
      }}
    />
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
              {gateShown ? (
                <p role="alert" className="honest-note">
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

      <BottomNav
        view={view}
        user={user}
        moreOpen={moreOpen}
        moreRef={moreRef}
        goTo={goTo}
        onToggleMore={() => setMoreOpen((open) => !open)}
        handleSignOut={handleSignOut}
      />

      {shortcutsOpen ? (
        <div className="command-backdrop">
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
              className="btn-accent"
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
          onClose={() => setPaletteOpen(false)}
          onNavigate={goTo}
          onSelectCompany={selectCompany}
          onAsk={askQuestion}
        />
      ) : null}
    </div>
  );
}
