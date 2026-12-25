import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, type UserProfile } from "../../api/client";
import { BrandMark } from "../shell/BrandMark";
import { stripTokenFromUrl, tokenFromHash, type View } from "../shell/views";
import { LoginForm } from "./LoginForm";
import { PasswordResetPanel } from "./PasswordResetPanel";
import { RegisterForm } from "./RegisterForm";
import { VerifyEmailForm } from "./VerifyEmailForm";

type LocalState =
  | { kind: "form" }
  | { kind: "check-email"; email: string }
  | { kind: "forgot-sent" }
  | { kind: "verify-success" }
  | { kind: "reset-success" }
  | { kind: "unverified"; user: UserProfile };

/**
 * Auth split screen (brief section 7): forest panel left, cream form
 * card right, wired to the real M11 endpoints through the existing
 * client functions. Email delivery is not wired yet (D-M04), so the
 * check-email and forgot states say so plainly instead of promising
 * mail that may never arrive. There is no resend endpoint, so no
 * resend button is shown.
 */
export function AuthSplitScreen({
  view,
  gateShown,
  onNavigate,
  onSignedIn,
}: {
  view: View;
  gateShown: boolean;
  onNavigate: (view: View) => void;
  onSignedIn: (user: UserProfile) => void;
}) {
  const { t, i18n } = useTranslation();
  const [prevView, setPrevView] = useState(view);
  const [local, setLocal] = useState<LocalState>(() =>
    view === "check-email"
      ? { kind: "check-email", email: sessionStorage.getItem("siftly-check-email") ?? "" }
      : { kind: "form" },
  );
  const [errorMessage, setErrorMessage] = useState("");
  const [requestId, setRequestId] = useState("");
  const [statusMessage, setStatusMessage] = useState("");

  // The verify/reset form below reads the link token during this
  // render; once mounted, remove it from the URL so it is not
  // exposed by later navigation, copied links or screenshots.
  useEffect(() => {
    if (view === "verify-email" || view === "reset-password") {
      stripTokenFromUrl();
    }
  }, [view]);

  if (view !== prevView) {
    setPrevView(view);
    setLocal(
      view === "check-email"
        ? { kind: "check-email", email: sessionStorage.getItem("siftly-check-email") ?? "" }
        : { kind: "form" },
    );
    setErrorMessage("");
    setRequestId("");
    setStatusMessage("");
  }

  const handleError = (err: unknown) => {
    setStatusMessage("");
    if (err instanceof ApiError) {
      // Lockout and rate-limit wording comes from the backend.
      setErrorMessage(err.displayMessage((key: string) => t(key), i18n.language));
      setRequestId(err.requestId !== "-" ? err.requestId : "");
      return;
    }
    setErrorMessage(t("auth.genericError"));
    setRequestId("");
  };

  const clearMessages = () => {
    setErrorMessage("");
    setRequestId("");
    setStatusMessage("");
  };

  const form = (() => {
    if (local.kind === "check-email") {
      return (
        <div className="stack">
          <h1 className="screen-heading">{t("auth.checkEmailHeading")}</h1>
          <p>{t("auth.checkEmailBody", { email: local.email })}</p>
          <p className="honest-note">{t("auth.emailDeliveryNote")}</p>
          <p className="muted small">{t("auth.spamHint")}</p>
          <div className="row">
            <button type="button" className="btn-accent" onClick={() => onNavigate("verify-email")}>
              {t("auth.goVerify")}
            </button>
            <button type="button" className="btn-ghost" onClick={() => onNavigate("register")}>
              {t("auth.changeEmail")}
            </button>
          </div>
        </div>
      );
    }
    if (local.kind === "forgot-sent") {
      return (
        <div className="stack">
          <h1 className="screen-heading">{t("auth.forgotSentHeading")}</h1>
          <p>{t("auth.forgotSentBody")}</p>
          <p className="honest-note">{t("auth.emailDeliveryNote")}</p>
          <div className="row">
            <button
              type="button"
              className="btn-accent"
              onClick={() => onNavigate("reset-password")}
            >
              {t("auth.goReset")}
            </button>
            <button type="button" className="btn-ghost" onClick={() => onNavigate("login")}>
              {t("auth.signIn")}
            </button>
          </div>
        </div>
      );
    }
    if (local.kind === "verify-success") {
      return (
        <div className="stack">
          <h1 className="screen-heading">{t("auth.verifySuccessHeading")}</h1>
          <p>{t("auth.verifySuccessBody")}</p>
          <button type="button" className="btn-accent" onClick={() => onNavigate("login")}>
            {t("auth.continueToLogin")}
          </button>
        </div>
      );
    }
    if (local.kind === "reset-success") {
      return (
        <div className="stack">
          <h1 className="screen-heading">{t("auth.resetSuccessHeading")}</h1>
          <p>{t("auth.resetSuccessBody")}</p>
          <button type="button" className="btn-accent" onClick={() => onNavigate("login")}>
            {t("auth.continueToLogin")}
          </button>
        </div>
      );
    }
    if (local.kind === "unverified") {
      return (
        <div className="stack">
          <h1 className="screen-heading">{t("auth.unverifiedHeading")}</h1>
          <p>{t("auth.unverifiedBody")}</p>
          <p className="honest-note">{t("auth.emailDeliveryNote")}</p>
          <div className="row">
            <button type="button" className="btn-accent" onClick={() => onSignedIn(local.user)}>
              {t("auth.continueAnyway")}
            </button>
            <button type="button" className="btn-ghost" onClick={() => onNavigate("verify-email")}>
              {t("auth.verifyNow")}
            </button>
          </div>
        </div>
      );
    }

    if (view === "register") {
      return (
        <>
          <RegisterForm
            onRegistered={(_user, email) => {
              clearMessages();
              sessionStorage.setItem("siftly-check-email", email);
              setLocal({ kind: "check-email", email });
              onNavigate("check-email");
            }}
            onError={handleError}
            onNavigateLegal={(page) =>
              onNavigate(page === "terms" ? "legal-terms" : "legal-privacy")
            }
          />
          <p className="auth-links">
            <span>{t("auth.haveAccount")}</span>
            <button type="button" onClick={() => onNavigate("login")}>
              {t("auth.signIn")}
            </button>
          </p>
        </>
      );
    }
    if (view === "verify-email" || view === "check-email") {
      return (
        <VerifyEmailForm
          initialToken={tokenFromHash(window.location.hash)}
          onVerified={() => {
            clearMessages();
            setLocal({ kind: "verify-success" });
          }}
          onError={handleError}
        />
      );
    }
    if (view === "forgot-password") {
      return (
        <>
          <PasswordResetPanel
            mode="request"
            onMessage={setStatusMessage}
            onError={handleError}
            onRequested={() => {
              clearMessages();
              setLocal({ kind: "forgot-sent" });
            }}
          />
          <p className="auth-links">
            <button type="button" onClick={() => onNavigate("login")}>
              {t("auth.signIn")}
            </button>
          </p>
        </>
      );
    }
    if (view === "reset-password") {
      return (
        <PasswordResetPanel
          mode="confirm"
          initialToken={tokenFromHash(window.location.hash)}
          onMessage={setStatusMessage}
          onError={handleError}
          onConfirmed={() => {
            clearMessages();
            setLocal({ kind: "reset-success" });
          }}
        />
      );
    }
    return (
      <>
        <LoginForm
          hasAuthError={errorMessage !== ""}
          onSuccess={(user) => {
            clearMessages();
            if (!user.email_verified) {
              setLocal({ kind: "unverified", user });
              return;
            }
            onSignedIn(user);
          }}
          onError={handleError}
        />
        <p className="auth-links">
          <button type="button" onClick={() => onNavigate("forgot-password")}>
            {t("auth.forgotPassword")}
          </button>
          <span>{t("auth.noAccount")}</span>
          <button type="button" onClick={() => onNavigate("register")}>
            {t("auth.createAccount")}
          </button>
        </p>
      </>
    );
  })();

  return (
    <div className="auth-split">
      <div className="auth-form-side" style={{ order: 2 }}>
        <section className="auth-card" aria-label={t("auth.accountAccess")}>
          {gateShown ? (
            <p role="alert" className="honest-note">
              <strong>{t("gate.title")}</strong> — {t("gate.message")}
            </p>
          ) : null}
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
          {form}
          <p style={{ marginTop: 18 }}>
            <small className="muted">{t("auth.storageRule")}</small>
          </p>
        </section>
      </div>
      {/* Visual order only (grid order): the form side is first in the
          DOM so the page h1 comes before this panel heading. */}
      <aside className="auth-forest" style={{ order: 1 }}>
        <BrandMark size={38} onHome={() => onNavigate("landing")} />
        <h2>{t("auth.authHeadline")}</h2>
        <p className="auth-motto">“{t("brand.motto")}”</p>
        <ul className="trust-bullets">
          {[1, 2, 3].map((item) => (
            <li key={item}>
              <span className="gold-diamond" aria-hidden="true" />
              <span>{t(`auth.authTrust${item}`)}</span>
            </li>
          ))}
        </ul>
        <p className="small" style={{ marginTop: "auto", color: "var(--color-sidebar-muted)" }}>
          {t("app.educationalNotice")}
        </p>
        <button
          type="button"
          className="nav-item"
          style={{ width: "fit-content" }}
          onClick={() => onNavigate("landing")}
        >
          {t("auth.backHome")}
        </button>
      </aside>
    </div>
  );
}
