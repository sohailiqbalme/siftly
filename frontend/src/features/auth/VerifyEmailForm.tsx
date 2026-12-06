import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { verifyEmailToken, type UserProfile } from "./authClient";

export function VerifyEmailForm({
  onVerified,
  onError,
}: {
  onVerified: (user: UserProfile) => void;
  onError: (err: unknown) => void;
}) {
  const { t } = useTranslation();
  const [token, setToken] = useState("");

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const user = await verifyEmailToken(token);
      onVerified(user);
    } catch (err) {
      onError(err);
    }
  };

  return (
    <form onSubmit={(e) => void handleSubmit(e)}>
      <h2>{t("auth.verifyHeading")}</h2>
      <p>{t("auth.verificationNotice")}</p>
      <label>
        {t("auth.token")}
        <input type="text" value={token} onChange={(e) => setToken(e.target.value)} required />
      </label>
      <button type="submit">{t("auth.verifyEmail")}</button>
    </form>
  );
}
