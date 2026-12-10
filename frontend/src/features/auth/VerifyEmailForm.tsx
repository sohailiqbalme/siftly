import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { verifyEmailToken, type UserProfile } from "../../api/client";

export function VerifyEmailForm({
  onVerified,
  onError,
}: {
  onVerified: (user: UserProfile) => void;
  onError: (err: unknown) => void;
}) {
  const { t } = useTranslation();
  const [token, setToken] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setSubmitting(true);
    try {
      const user = await verifyEmailToken(token);
      onVerified(user);
    } catch (err) {
      onError(err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={(e) => void handleSubmit(e)}>
      <h2 className="screen-heading">{t("auth.verifyHeading")}</h2>
      <p>{t("auth.verificationNotice")}</p>
      <label>
        {t("auth.token")}
        <input
          type="text"
          name="token"
          autoComplete="one-time-code"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          required
        />
      </label>
      <button type="submit" disabled={submitting}>
        {submitting ? t("auth.pleaseWait") : t("auth.verifyEmail")}
      </button>
    </form>
  );
}
