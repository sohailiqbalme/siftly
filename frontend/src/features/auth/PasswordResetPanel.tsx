import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { MIN_PASSWORD_LENGTH, confirmPasswordReset, requestPasswordReset } from "../../api/client";

export function PasswordResetPanel({
  onMessage,
  onError,
}: {
  onMessage: (text: string) => void;
  onError: (err: unknown) => void;
}) {
  const { t, i18n } = useTranslation();
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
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
    setConfirming(true);
    try {
      const res = await confirmPasswordReset({ token, new_password: newPassword });
      onMessage(isUrdu ? res.message_ur : res.message);
    } catch (err) {
      onError(err);
    } finally {
      setConfirming(false);
    }
  };

  return (
    <div>
      <form onSubmit={(e) => void handleRequest(e)}>
        <h2 className="screen-heading">{t("auth.resetHeading")}</h2>
        <p>{t("auth.resetStep1")}</p>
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
        <button type="submit" disabled={requesting}>
          {requesting ? t("auth.pleaseWait") : t("auth.requestPasswordReset")}
        </button>
      </form>

      <form onSubmit={(e) => void handleConfirm(e)}>
        <h3>{t("auth.resetConfirmHeading")}</h3>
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
        <label>
          {t("auth.newPassword")}
          <input
            type="password"
            name="new-password"
            autoComplete="new-password"
            minLength={MIN_PASSWORD_LENGTH}
            maxLength={256}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            aria-describedby="reset-password-hint"
            required
          />
        </label>
        <p id="reset-password-hint">{t("auth.passwordMinHint", { min: MIN_PASSWORD_LENGTH })}</p>
        <button type="submit" disabled={confirming}>
          {confirming ? t("auth.pleaseWait") : t("auth.confirmPasswordReset")}
        </button>
      </form>
    </div>
  );
}
