import { useRef, useState, type FocusEvent, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { loginAccount, type UserProfile } from "../../api/client";
import { PasswordField } from "./PasswordField";

type FieldErrors = {
  email?: string;
  password?: string;
};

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
  const [errors, setErrors] = useState<FieldErrors>({});
  const [submittedOnce, setSubmittedOnce] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  const validate = (): FieldErrors => {
    const nextErrors: FieldErrors = {};
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      nextErrors.email = t("auth.errorEmailInvalid");
    }
    if (password === "") {
      nextErrors.password = t("auth.errorPasswordRequired");
    }
    return nextErrors;
  };

  // After the first submit attempt, each field re-checks itself when
  // the user leaves it.
  const handleBlur = (event: FocusEvent<HTMLFormElement>) => {
    if (!submittedOnce) return;
    const fieldName = (event.target as HTMLElement).getAttribute?.("name");
    if (fieldName !== "email" && fieldName !== "password") return;
    const all = validate();
    setErrors((prev) => ({ ...prev, [fieldName]: all[fieldName] }));
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setSubmittedOnce(true);
    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      if (nextErrors.email) {
        emailRef.current?.focus();
      } else {
        passwordRef.current?.focus();
      }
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

  const emailDescribedBy =
    [hasAuthError ? "auth-error" : null, errors.email ? "login-email-error" : null]
      .filter(Boolean)
      .join(" ") || undefined;
  const passwordDescribedBy =
    [hasAuthError ? "auth-error" : null, errors.password ? "login-password-error" : null]
      .filter(Boolean)
      .join(" ") || undefined;

  return (
    <form noValidate onSubmit={(e) => void handleSubmit(e)} onBlur={handleBlur}>
      <h1 className="screen-heading">{t("auth.loginHeading")}</h1>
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
          aria-invalid={hasAuthError === true || Boolean(errors.email)}
          aria-describedby={emailDescribedBy}
          required
        />
      </label>
      {errors.email ? (
        <p id="login-email-error" role="alert">
          {errors.email}
        </p>
      ) : null}
      <PasswordField
        label={t("auth.password")}
        name="password"
        autoComplete="current-password"
        inputRef={passwordRef}
        value={password}
        onChange={(value) => {
          setPassword(value);
          setErrors((prev) => ({ ...prev, password: undefined }));
        }}
        invalid={hasAuthError === true || Boolean(errors.password)}
        describedBy={passwordDescribedBy}
      />
      {errors.password ? (
        <p id="login-password-error" role="alert">
          {errors.password}
        </p>
      ) : null}
      <button type="submit" className="btn-accent" disabled={submitting}>
        {submitting ? t("auth.pleaseWait") : t("auth.signIn")}
      </button>
    </form>
  );
}
