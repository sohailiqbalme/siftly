import { useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { MIN_PASSWORD_LENGTH, registerAccount, type UserProfile } from "../../api/client";

type FieldErrors = {
  name?: string;
  email?: string;
  password?: string;
};

export function RegisterForm({
  onRegistered,
  onError,
}: {
  onRegistered: (user: UserProfile) => void;
  onError: (err: unknown) => void;
}) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [submitting, setSubmitting] = useState(false);
  const nameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) {
      return;
    }
    const nextErrors: FieldErrors = {};
    if (!name.trim()) {
      nextErrors.name = t("auth.errorNameRequired");
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      nextErrors.email = t("auth.errorEmailInvalid");
    }
    if (password.length < MIN_PASSWORD_LENGTH) {
      nextErrors.password = t("auth.errorPasswordTooShort", { min: MIN_PASSWORD_LENGTH });
    }
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      // Announced via role="alert" below; move focus to the first field
      // that needs fixing.
      if (nextErrors.name) {
        nameRef.current?.focus();
      } else if (nextErrors.email) {
        emailRef.current?.focus();
      } else {
        passwordRef.current?.focus();
      }
      return;
    }
    setSubmitting(true);
    try {
      const user = await registerAccount({ name, email, password });
      onRegistered(user);
    } catch (err) {
      onError(err);
    } finally {
      setSubmitting(false);
    }
  };

  const passwordDescribedBy = errors.password
    ? "register-password-hint register-password-error"
    : "register-password-hint";

  return (
    <form onSubmit={(e) => void handleSubmit(e)}>
      <h2 className="screen-heading">{t("auth.registerHeading")}</h2>
      <label>
        {t("auth.name")}
        <input
          type="text"
          name="name"
          autoComplete="name"
          ref={nameRef}
          value={name}
          maxLength={120}
          onChange={(e) => {
            setName(e.target.value);
            setErrors((prev) => ({ ...prev, name: undefined }));
          }}
          aria-invalid={Boolean(errors.name)}
          aria-describedby={errors.name ? "register-name-error" : undefined}
          required
        />
      </label>
      {errors.name ? (
        <p id="register-name-error" role="alert">
          {errors.name}
        </p>
      ) : null}
      <label>
        {t("auth.email")}
        <input
          type="email"
          name="email"
          autoComplete="email"
          ref={emailRef}
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            setErrors((prev) => ({ ...prev, email: undefined }));
          }}
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? "register-email-error" : undefined}
          required
        />
      </label>
      {errors.email ? (
        <p id="register-email-error" role="alert">
          {errors.email}
        </p>
      ) : null}
      <label>
        {t("auth.password")}
        <input
          type="password"
          name="password"
          autoComplete="new-password"
          ref={passwordRef}
          minLength={MIN_PASSWORD_LENGTH}
          maxLength={256}
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            setErrors((prev) => ({ ...prev, password: undefined }));
          }}
          aria-invalid={Boolean(errors.password)}
          aria-describedby={passwordDescribedBy}
          required
        />
      </label>
      <p id="register-password-hint">{t("auth.passwordMinHint", { min: MIN_PASSWORD_LENGTH })}</p>
      {errors.password ? (
        <p id="register-password-error" role="alert">
          {errors.password}
        </p>
      ) : null}
      <button type="submit" disabled={submitting}>
        {submitting ? t("auth.pleaseWait") : t("auth.createAccount")}
      </button>
    </form>
  );
}
