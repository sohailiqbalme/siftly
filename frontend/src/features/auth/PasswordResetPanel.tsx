import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { confirmPasswordReset, requestPasswordReset } from "./authClient";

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
  const isUrdu = normalizeLanguage(i18n.language) === "ur";

  const handleRequest = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const res = await requestPasswordReset(email);
      onMessage(isUrdu ? res.message_ur : res.message);
    } catch (err) {
      onError(err);
    }
  };

  const handleConfirm = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const res = await confirmPasswordReset({ token, new_password: newPassword });
      onMessage(isUrdu ? res.message_ur : res.message);
    } catch (err) {
      onError(err);
    }
  };

  return (
    <div>
      <form onSubmit={(e) => void handleRequest(e)}>
        <h2>{t("auth.resetHeading")}</h2>
        <label>
          {t("auth.email")}
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <button type="submit">{t("auth.requestPasswordReset")}</button>
      </form>

      <form onSubmit={(e) => void handleConfirm(e)}>
        <h3>{t("auth.resetConfirmHeading")}</h3>
        <label>
          {t("auth.token")}
          <input type="text" value={token} onChange={(e) => setToken(e.target.value)} required />
        </label>
        <label>
          {t("auth.newPassword")}
          <input
            type="password"
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
        </label>
        <button type="submit">{t("auth.confirmPasswordReset")}</button>
      </form>
    </div>
  );
}
