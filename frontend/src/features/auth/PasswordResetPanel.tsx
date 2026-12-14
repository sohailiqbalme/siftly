import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { MIN_PASSWORD_LENGTH, confirmPasswordReset, requestPasswordReset } from "../../api/client";
import { PasswordField, StrengthMeter } from "./PasswordField";

export function PasswordResetPanel({
  onMessage,
  onError,
  mode = "both",
  initialToken = "",
  onRequested,
  onConfirmed,
}: {
  onMessage: (text: string) => void;
  onError: (err: unknown) => void;
  mode?: "request" | "confirm" | "both";
  initialToken?: string;
  onRequested?: () => void;
  onConfirmed?: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [email, setEmail] = useState("");
  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [confirmError, setConfirmError] = useState("");
  const [requesting, setRequesting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const isUrdu = normalizeLanguage(i18n.language) === "ur";

  const handleRequest = async (event: FormEvent) => {
    event.preventDefault();
    if (requesting) {
      return;
    }
    setRequesting(true);
    try {
      const res = await requestPasswordReset(email);
      onMessage(isUrdu ? res.message_ur : res.message);
      onRequested?.();
    } catch (err) {
      onError(err);
    } finally {
      setRequesting(false);
    }
  };

  const handleConfirm = async (event: FormEvent) => {
    event.preventDefault();
    if (confirming) {
      return;
    }
    if (confirm !== newPassword) {
      setConfirmError(t("auth.errorPasswordMismatch"));
      return;
    }
    setConfirmError("");
    setConfirming(true);
    try {
      const res = await confirmPasswordReset({ token, new_password: newPassword });
      onMessage(isUrdu ? res.message_ur : res.message);
      onConfirmed?.();
    } catch (err) {
      onError(err);
    } finally {
      setConfirming(false);
    }
  };

  const ConfirmHeading = mode === "confirm" ? "h1" : "h2";
  return (
    <div>
      {mode !== "confirm" ? (
        <form onSubmit={(e) => void handleRequest(e)}>
          <h1 className="screen-heading">{t("auth.resetHeading")}</h1>
          <p>{t("auth.resetStep1")}</p>
          <p className="honest-note">{t("auth.emailDeliveryNote")}</p>
          <label>
            {t("auth.email")}
            <input
              type="email"
              name="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </label>
          <button type="submit" className="btn-accent" disabled={requesting}>
            {requesting ? t("auth.pleaseWait") : t("auth.requestPasswordReset")}
          </button>
        </form>
      ) : null}

      {mode !== "request" ? (
        <form onSubmit={(e) => void handleConfirm(e)}>
          <ConfirmHeading className={mode === "confirm" ? "screen-heading" : undefined}>
            {t("auth.resetConfirmHeading")}
          </ConfirmHeading>
          <p>{t("auth.resetStep2")}</p>
          <p id="reset-token-hint">{t("auth.resetTokenHint")}</p>
          <label>
            {t("auth.token")}
            <input
              type="text"
              name="token"
              autoComplete="one-time-code"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              aria-describedby="reset-token-hint"
              required
            />
          </label>
          <PasswordField
            label={t("auth.newPassword")}
            name="new-password"
            autoComplete="new-password"
            minLength={MIN_PASSWORD_LENGTH}
            value={newPassword}
            onChange={setNewPassword}
            describedBy="reset-password-hint"
          />
          <StrengthMeter password={newPassword} />
          <p id="reset-password-hint">{t("auth.passwordMinHint", { min: MIN_PASSWORD_LENGTH })}</p>
          <PasswordField
            label={t("auth.confirmPassword")}
            name="confirm-password"
            autoComplete="new-password"
            value={confirm}
            onChange={(value) => {
              setConfirm(value);
              setConfirmError("");
            }}
            invalid={Boolean(confirmError)}
            describedBy={confirmError ? "reset-confirm-error" : undefined}
          />
          {confirmError ? (
            <p id="reset-confirm-error" role="alert">
              {confirmError}
            </p>
          ) : null}
          <button type="submit" className="btn-accent" disabled={confirming}>
            {confirming ? t("auth.pleaseWait") : t("auth.confirmPasswordReset")}
          </button>
        </form>
      ) : null}
    </div>
  );
}
