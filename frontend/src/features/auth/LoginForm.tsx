import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { loginAccount, type UserProfile } from "./authClient";

export function LoginForm({
  onSuccess,
  onError,
}: {
  onSuccess: (user: UserProfile) => void;
  onError: (err: unknown) => void;
}) {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const user = await loginAccount({ email, password });
      onSuccess(user);
    } catch (err) {
      onError(err);
    }
  };

  return (
    <form onSubmit={(e) => void handleSubmit(e)}>
      <h2>{t("auth.loginHeading")}</h2>
      <label>
        {t("auth.email")}
        <input
          type="email"
          name="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
      </label>
      <label>
        {t("auth.password")}
        <input
          type="password"
          name="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </label>
      <button type="submit">{t("auth.signIn")}</button>
    </form>
  );
}
