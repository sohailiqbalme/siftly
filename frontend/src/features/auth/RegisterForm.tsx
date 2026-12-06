import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { registerAccount, type UserProfile } from "./authClient";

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

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const user = await registerAccount({ name, email, password });
      onRegistered(user);
    } catch (err) {
      onError(err);
    }
  };

  return (
    <form onSubmit={(e) => void handleSubmit(e)}>
      <h2>{t("auth.registerHeading")}</h2>
      <label>
        {t("auth.name")}
        <input
          type="text"
          name="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
      </label>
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
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </label>
      <p>{t("auth.passwordMinHint")}</p>
      <button type="submit">{t("auth.createAccount")}</button>
    </form>
  );
}
