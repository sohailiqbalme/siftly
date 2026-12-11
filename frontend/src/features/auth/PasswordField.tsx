import { useState, type KeyboardEvent, type Ref } from "react";
import { useTranslation } from "react-i18next";

/** Password strength 0-4 for the meter: length, mixed case, digit,
 * symbol. Guidance only — the backend policy is the minimum length. */
export function passwordStrength(password: string): number {
  if (!password) return 0;
  let score = 0;
  if (password.length >= 8) score += 1;
  if (password.length >= 12) score += 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/\d/.test(password) && /[^A-Za-z0-9]/.test(password)) score += 1;
  return Math.max(1, Math.min(4, score));
}

export function StrengthMeter({ password }: { password: string }) {
  const { t } = useTranslation();
  const strength = passwordStrength(password);
  const labelKey = [
    "strengthWeak",
    "strengthWeak",
    "strengthFair",
    "strengthGood",
    "strengthStrong",
  ][strength];
  return (
    <div>
      <div
        className="strength-meter"
        role="img"
        aria-label={`${t("auth.strengthLabel")}: ${t(`auth.${labelKey}`)}`}
      >
        {[1, 2, 3, 4].map((segment) => (
          <span key={segment} data-on={segment <= strength} />
        ))}
      </div>
      {password ? (
        <p className="field-hint">
          {t("auth.strengthLabel")}: {t(`auth.${labelKey}`)}
        </p>
      ) : null}
    </div>
  );
}

/** Labelled password input with show/hide and a caps-lock hint. */
export function PasswordField({
  label,
  name,
  autoComplete,
  value,
  onChange,
  inputRef,
  minLength,
  invalid,
  describedBy,
}: {
  label: string;
  name: string;
  autoComplete: string;
  value: string;
  onChange: (value: string) => void;
  inputRef?: Ref<HTMLInputElement>;
  minLength?: number;
  invalid?: boolean;
  describedBy?: string;
}) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);
  const [capsLock, setCapsLock] = useState(false);

  const onKey = (event: KeyboardEvent<HTMLInputElement>) => {
    setCapsLock(event.getModifierState?.("CapsLock") ?? false);
  };

  return (
    <label>
      {label}
      <span className="password-wrap" style={{ display: "block" }}>
        <input
          type={visible ? "text" : "password"}
          name={name}
          autoComplete={autoComplete}
          ref={inputRef}
          value={value}
          minLength={minLength}
          maxLength={256}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={onKey}
          onKeyUp={onKey}
          aria-label={label}
          aria-invalid={invalid === true}
          aria-describedby={describedBy}
          required
        />
        <button
          type="button"
          className="password-toggle"
          aria-pressed={visible}
          onClick={() => setVisible((shown) => !shown)}
        >
          {visible ? t("auth.hidePassword") : t("auth.showPassword")}
        </button>
      </span>
      {capsLock ? (
        <span role="status" className="field-hint">
          {t("auth.capsLock")}
        </span>
      ) : null}
    </label>
  );
}
