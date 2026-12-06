import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { AuthApiError, fetchCurrentUser, type UserProfile } from "./authClient";
import { LoginForm } from "./LoginForm";
import { PasswordResetPanel } from "./PasswordResetPanel";
import { ProfilePanel } from "./ProfilePanel";
import { RegisterForm } from "./RegisterForm";
import { VerifyEmailForm } from "./VerifyEmailForm";

type AuthTab = "login" | "register" | "reset" | "verify";

export function AuthWorkspace() {
  const { t, i18n } = useTranslation();
  const [tab, setTab] = useState<AuthTab>("login");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState<string>("");

  useEffect(() => {
    let active = true;
    void fetchCurrentUser()
      .then((loaded) => {
        if (active && loaded) {
          setUser(loaded);
        }
      })
      .catch(() => {
        // Unauthenticated visitors stay on guest view.
      });
    return () => {
      active = false;
    };
  }, []);

  const handleError = (err: unknown) => {
    setStatusMessage("");
    if (err instanceof AuthApiError) {
      setErrorMessage(err.localizedMessage(i18n.language));
      return;
    }
    setErrorMessage(t("app.educationalNotice"));
  };

  const handleMessage = (msg: string) => {
    setErrorMessage("");
    setStatusMessage(msg);
  };

  return (
    <section aria-label="Account access">
      <p role="note">{t("app.educationalNotice")}</p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}
      {errorMessage ? <p role="alert">{errorMessage}</p> : null}

      {user ? (
        <ProfilePanel
          user={user}
          onUserUpdated={(updated) => {
            setErrorMessage("");
            setUser(updated);
          }}
          onSignedOut={() => setUser(null)}
          onMessage={handleMessage}
          onError={handleError}
        />
      ) : (
        <div>
          <nav aria-label="Authentication navigation" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "login"}
              onClick={() => setTab("login")}
            >
              {t("auth.tabLogin")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "register"}
              onClick={() => setTab("register")}
            >
              {t("auth.tabRegister")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "reset"}
              onClick={() => setTab("reset")}
            >
              {t("auth.tabReset")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "verify"}
              onClick={() => setTab("verify")}
            >
              {t("auth.tabVerify")}
            </button>
          </nav>

          {tab === "login" ? (
            <LoginForm
              onSuccess={(loggedIn) => {
                setErrorMessage("");
                setStatusMessage("");
                setUser(loggedIn);
              }}
              onError={handleError}
            />
          ) : null}

          {tab === "register" ? (
            <RegisterForm
              onRegistered={() => {
                setErrorMessage("");
                setStatusMessage(t("auth.verificationNotice"));
                setTab("verify");
              }}
              onError={handleError}
            />
          ) : null}

          {tab === "reset" ? (
            <PasswordResetPanel onMessage={handleMessage} onError={handleError} />
          ) : null}

          {tab === "verify" ? (
            <VerifyEmailForm
              onVerified={(verifiedUser) => {
                setErrorMessage("");
                setStatusMessage(t("auth.emailVerifiedYes"));
                if (user) {
                  setUser(verifiedUser);
                } else {
                  setTab("login");
                }
              }}
              onError={handleError}
            />
          ) : null}
        </div>
      )}
    </section>
  );
}
