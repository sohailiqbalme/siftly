import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection } from "@siftly/i18n";
import { ApiError, fetchCurrentUser, type UserProfile } from "../../api/client";
import { LoginForm } from "./LoginForm";
import { PasswordResetPanel } from "./PasswordResetPanel";
import { ProfilePanel } from "./ProfilePanel";
import { RegisterForm } from "./RegisterForm";
import { VerifyEmailForm } from "./VerifyEmailForm";

type AuthTab = "login" | "register" | "reset" | "verify";

const TABS: AuthTab[] = ["login", "register", "reset", "verify"];

const TAB_LABEL_KEYS: Record<AuthTab, string> = {
  login: "auth.tabLogin",
  register: "auth.tabRegister",
  reset: "auth.tabReset",
  verify: "auth.tabVerify",
};

export function AuthWorkspace({
  onUserChange,
  initialTab = "login",
}: {
  onUserChange?: (user: UserProfile | null) => void;
  /** The tab to open on: the cover's "Create account" opens register. */
  initialTab?: AuthTab;
}) {
  const { t, i18n } = useTranslation();
  const [tab, setTab] = useState<AuthTab>(initialTab);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [requestId, setRequestId] = useState<string>("");
  const [checkingSession, setCheckingSession] = useState(true);
  const panelRef = useRef<HTMLDivElement>(null);
  const firstViewRef = useRef(true);
  // Set when the tab changes from an arrow key, so the panel-focus effect
  // below does not steal focus back from the tab the user is arrowing
  // through. Clicks and programmatic tab changes still move focus.
  const suppressPanelFocusRef = useRef(false);

  // Tell the shell about the user at the same moment the local state
  // changes, so a login gate never sees a stale signed-out user.
  const updateUser = useCallback(
    (next: UserProfile | null) => {
      setUser(next);
      onUserChange?.(next);
    },
    [onUserChange],
  );

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await fetchCurrentUser();
        if (active && loaded) {
          updateUser(loaded);
        }
      } catch {
        // Unauthenticated visitors stay on guest view.
      } finally {
        if (active) {
          setCheckingSession(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [updateUser]);

  // Move focus to the new panel when the view changes, so keyboard and
  // screen-reader users land on the new content. The first render is
  // skipped so loading the page does not steal focus.
  useEffect(() => {
    if (firstViewRef.current) {
      firstViewRef.current = false;
      return;
    }
    if (suppressPanelFocusRef.current) {
      suppressPanelFocusRef.current = false;
      return;
    }
    panelRef.current?.focus();
  }, [tab, user]);

  const handleError = (err: unknown) => {
    setStatusMessage("");
    if (err instanceof ApiError) {
      // displayMessage falls back to the i18n apiErrors key when the
      // backend sent no message text; localizedMessage would show
      // nothing at all for such an error.
      setErrorMessage(err.displayMessage((key: string) => t(key), i18n.language));
      setRequestId(err.requestId !== "-" ? err.requestId : "");
      return;
    }
    setErrorMessage(t("auth.genericError"));
    setRequestId("");
  };

  const handleMessage = (msg: string) => {
    setErrorMessage("");
    setRequestId("");
    setStatusMessage(msg);
  };

  const switchTab = (nextTab: AuthTab) => {
    // A stale error from one tab must not follow the user to the next.
    setErrorMessage("");
    setRequestId("");
    setTab(nextTab);
  };

  const handleTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex: number | null = null;
    // In RTL (Urdu) Left/Right swap: Left moves forward, Right moves back.
    const isRtl = getTextDirection(i18n.language) === "rtl";
    const forwardKey = isRtl ? "ArrowLeft" : "ArrowRight";
    const backKey = isRtl ? "ArrowRight" : "ArrowLeft";
    if (event.key === forwardKey || event.key === "ArrowDown") {
      nextIndex = (index + 1) % TABS.length;
    } else if (event.key === backKey || event.key === "ArrowUp") {
      nextIndex = (index - 1 + TABS.length) % TABS.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = TABS.length - 1;
    }
    if (nextIndex === null) {
      return;
    }
    event.preventDefault();
    const nextTab = TABS[nextIndex];
    suppressPanelFocusRef.current = true;
    switchTab(nextTab);
    document.getElementById(`auth-tab-${nextTab}`)?.focus();
  };

  return (
    <section className="clay-card auth-shell stack" aria-label={t("auth.accountAccess")}>
      <p role="note">{t("app.educationalNotice")}</p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}
      {errorMessage ? (
        <>
          <p role="alert" id="auth-error">
            {errorMessage}
          </p>
          {requestId ? (
            <p>
              <small>{t("auth.requestId", { id: requestId })}</small>
            </p>
          ) : null}
        </>
      ) : null}

      {checkingSession ? (
        <p role="status">{t("auth.loadingSession")}</p>
      ) : user ? (
        // Plain focus target for the view change; the profile heading inside
        // is the announced content.
        <div ref={panelRef} tabIndex={-1}>
          <ProfilePanel
            user={user}
            onUserUpdated={(updated) => {
              setErrorMessage("");
              setRequestId("");
              updateUser(updated);
            }}
            onSignedOut={() => updateUser(null)}
            onMessage={handleMessage}
            onError={handleError}
          />
        </div>
      ) : (
        <div>
          <div
            className="auth-tabs-row"
            aria-label={t("auth.authenticationNavigation")}
            role="tablist"
          >
            {TABS.map((tabId, index) => (
              <button
                key={tabId}
                type="button"
                className="pill"
                role="tab"
                id={`auth-tab-${tabId}`}
                aria-controls="auth-panel"
                aria-selected={tab === tabId}
                tabIndex={tab === tabId ? 0 : -1}
                onClick={() => switchTab(tabId)}
                onKeyDown={(event) => handleTabKeyDown(event, index)}
              >
                {t(TAB_LABEL_KEYS[tabId])}
              </button>
            ))}
          </div>

          <div
            ref={panelRef}
            tabIndex={-1}
            role="tabpanel"
            id="auth-panel"
            aria-labelledby={`auth-tab-${tab}`}
          >
            {tab === "login" ? (
              <>
                <LoginForm
                  hasAuthError={errorMessage !== ""}
                  onSuccess={(loggedIn) => {
                    setErrorMessage("");
                    setRequestId("");
                    setStatusMessage("");
                    updateUser(loggedIn);
                  }}
                  onError={handleError}
                />
                <p>
                  <small>{t("auth.storageRule")}</small>
                </p>
              </>
            ) : null}

            {tab === "register" ? (
              <>
                <RegisterForm
                  onRegistered={() => {
                    setErrorMessage("");
                    setRequestId("");
                    setStatusMessage("");
                    setTab("verify");
                  }}
                  onError={handleError}
                />
                <p>
                  <small>{t("auth.storageRule")}</small>
                </p>
              </>
            ) : null}

            {tab === "reset" ? (
              <>
                <PasswordResetPanel onMessage={handleMessage} onError={handleError} />
                <p>
                  <small>{t("auth.storageRule")}</small>
                </p>
              </>
            ) : null}

            {tab === "verify" ? (
              <>
                <VerifyEmailForm
                  onVerified={() => {
                    setErrorMessage("");
                    setRequestId("");
                    setStatusMessage(t("auth.emailVerifiedYes"));
                    // Verification does not sign the user in; they sign in next.
                    setTab("login");
                  }}
                  onError={handleError}
                />
                <p>
                  <small>{t("auth.storageRule")}</small>
                </p>
              </>
            ) : null}
          </div>
        </div>
      )}
    </section>
  );
}
