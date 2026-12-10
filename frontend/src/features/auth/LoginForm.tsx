import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { loginAccount, type UserProfile } from "../../api/client";

export function LoginForm({
  onSuccess,
  onError,
  hasAuthError,
}: {
  onSuccess: (user: UserProfile) => void;
  onError: (err: unknown) => void;
  hasAuthError?: boolean;
}) {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setSubmitting(true);
    try {
      const user = await loginAccount({ email, password });
      onSuccess(user);
    } catch (err) {
      onError(err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={(e) => void handleSubmit(e)}>
      <h2 className="screen-heading">{t("auth.loginHeading")}</h2>
      <label>
        {t("auth.email")}
        <input
          type="email"
          name="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          aria-invalid={hasAuthError === true}
          aria-describedby={hasAuthError ? "auth-error" : undefined}
          required
        />
      </label>
      <label>
        {t("auth.password")}
        <input
          type="password"
          name="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          aria-invalid={hasAuthError === true}
          aria-describedby={hasAuthError ? "auth-error" : undefined}
          maxLength={256}
          required
        />
      </label>
      <button type="submit" disabled={submitting}>
        {submitting ? t("auth.pleaseWait") : t("auth.signIn")}
      </button>
    </form>
  );
}
