import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { verifyEmailToken, type UserProfile } from "../../api/client";

export function VerifyEmailForm({
  onVerified,
  onError,
  initialToken = "",
}: {
  onVerified: (user: UserProfile) => void;
  onError: (err: unknown) => void;
  initialToken?: string;
}) {
  const { t } = useTranslation();
  const [token, setToken] = useState(initialToken);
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
      <p className="honest-note">{t("auth.emailDeliveryNote")}</p>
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
      <button type="submit" className="btn-accent" disabled={submitting}>
        {submitting ? t("auth.pleaseWait") : t("auth.verifyEmail")}
      </button>
    </form>
  );
}
