import { useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { MIN_PASSWORD_LENGTH, registerAccount, type UserProfile } from "../../api/client";
import { PasswordField, StrengthMeter } from "./PasswordField";

type FieldErrors = {
  name?: string;
  email?: string;
  password?: string;
  confirm?: string;
  terms?: string;
};

export function RegisterForm({
  onRegistered,
  onError,
  onNavigateLegal,
}: {
  onRegistered: (user: UserProfile, email: string) => void;
  onError: (err: unknown) => void;
  onNavigateLegal?: (page: "terms" | "privacy") => void;
}) {
  const { t, i18n } = useTranslation();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [language, setLanguage] = useState<"en" | "ur">(
    i18n.language.startsWith("ur") ? "ur" : "en",
  );
  const [termsAccepted, setTermsAccepted] = useState(false);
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
    if (confirm !== password) {
      nextErrors.confirm = t("auth.errorPasswordMismatch");
    }
    if (!termsAccepted) {
      nextErrors.terms = t("auth.errorTermsRequired");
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
      onRegistered(user, email);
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
      <PasswordField
        label={t("auth.password")}
        name="password"
        autoComplete="new-password"
        inputRef={passwordRef}
        minLength={MIN_PASSWORD_LENGTH}
        value={password}
        onChange={(value) => {
          setPassword(value);
          setErrors((prev) => ({ ...prev, password: undefined }));
        }}
        invalid={Boolean(errors.password)}
        describedBy={passwordDescribedBy}
      />
      <StrengthMeter password={password} />
      <p id="register-password-hint">{t("auth.passwordMinHint", { min: MIN_PASSWORD_LENGTH })}</p>
      {errors.password ? (
        <p id="register-password-error" role="alert">
          {errors.password}
        </p>
      ) : null}
      <PasswordField
        label={t("auth.confirmPassword")}
        name="confirm-password"
        autoComplete="new-password"
        value={confirm}
        onChange={(value) => {
          setConfirm(value);
          setErrors((prev) => ({ ...prev, confirm: undefined }));
        }}
        invalid={Boolean(errors.confirm)}
        describedBy={errors.confirm ? "register-confirm-error" : undefined}
      />
      {errors.confirm ? (
        <p id="register-confirm-error" role="alert">
          {errors.confirm}
        </p>
      ) : null}
      <p className="label-caps">{t("auth.languageChoice")}</p>
      <div className="choice-pills" role="group" aria-label={t("auth.languageChoice")}>
        <button
          type="button"
          aria-pressed={language === "en"}
          onClick={() => {
            setLanguage("en");
            void i18n.changeLanguage("en");
          }}
        >
          {t("auth.languageEn")}
        </button>
        <button
          type="button"
          aria-pressed={language === "ur"}
          onClick={() => {
            setLanguage("ur");
            void i18n.changeLanguage("ur");
          }}
        >
          {t("auth.languageUr")}
        </button>
      </div>
      <p className="field-hint">{t("auth.languageDeviceNote")}</p>
      <label className="checkbox-row">
        <input
          type="checkbox"
          name="terms"
          checked={termsAccepted}
          onChange={(event) => {
            setTermsAccepted(event.target.checked);
            setErrors((prev) => ({ ...prev, terms: undefined }));
          }}
          aria-invalid={Boolean(errors.terms)}
          aria-describedby={errors.terms ? "register-terms-error" : undefined}
        />
        <span>
          {t("auth.termsPrefix")}{" "}
          <button
            type="button"
            onClick={() => onNavigateLegal?.("terms")}
            style={{ textDecoration: "underline", fontWeight: 700, minHeight: 44 }}
          >
            {t("auth.termsLink")}
          </button>{" "}
          {t("auth.termsAnd")}{" "}
          <button
            type="button"
            onClick={() => onNavigateLegal?.("privacy")}
            style={{ textDecoration: "underline", fontWeight: 700, minHeight: 44 }}
          >
            {t("auth.privacyLink")}
          </button>
        </span>
      </label>
      {errors.terms ? (
        <p id="register-terms-error" role="alert">
          {errors.terms}
        </p>
      ) : null}
      <button type="submit" className="btn-accent" disabled={submitting}>
        {submitting ? t("auth.pleaseWait") : t("auth.createAccount")}
      </button>
    </form>
  );
}
