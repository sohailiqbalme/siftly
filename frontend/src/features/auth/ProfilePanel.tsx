import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import {
  changeOwnPassword,
  deleteOwnAccount,
  logoutAccount,
  updateOwnProfile,
  type UserProfile,
} from "./authClient";

export function ProfilePanel({
  user,
  onUserUpdated,
  onSignedOut,
  onMessage,
  onError,
}: {
  user: UserProfile;
  onUserUpdated: (user: UserProfile) => void;
  onSignedOut: () => void;
  onMessage: (text: string) => void;
  onError: (err: unknown) => void;
}) {
  const { t, i18n } = useTranslation();
  const isUrdu = normalizeLanguage(i18n.language) === "ur";

  const [name, setName] = useState(user.name);
  const [bio, setBio] = useState(user.bio ?? "");
  const [languagePref, setLanguagePref] = useState<"en" | "ur">(
    user.language_preference === "ur" ? "ur" : "en",
  );
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const handleSaveProfile = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const updated = await updateOwnProfile({
        name,
        bio,
        language_preference: languagePref,
      });
      onUserUpdated(updated);
      void i18n.changeLanguage(updated.language_preference);
    } catch (err) {
      onError(err);
    }
  };

  const handleChangePassword = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const res = await changeOwnPassword({
        old_password: oldPassword,
        new_password: newPassword,
      });
      setOldPassword("");
      setNewPassword("");
      onMessage(isUrdu ? res.message_ur : res.message);
    } catch (err) {
      onError(err);
    }
  };

  const handleSignOut = async () => {
    try {
      const res = await logoutAccount();
      onMessage(isUrdu ? res.message_ur : res.message);
      onSignedOut();
    } catch (err) {
      onError(err);
    }
  };

  const handleDelete = async (event: FormEvent) => {
    event.preventDefault();
    if (!confirmDelete) {
      onMessage(t("auth.deleteConfirmRequired"));
      return;
    }
    try {
      const res = await deleteOwnAccount(true);
      onMessage(isUrdu ? res.message_ur : res.message);
      onSignedOut();
    } catch (err) {
      onError(err);
    }
  };

  return (
    <section>
      <h2>{t("auth.profileHeading")}</h2>
      <p>
        {t("auth.email")}: {user.email} (
        {user.email_verified ? t("auth.emailVerifiedYes") : t("auth.emailVerifiedNo")})
      </p>
      <p>
        {t("auth.role")}: {user.role}
      </p>

      <form onSubmit={(e) => void handleSaveProfile(e)}>
        <label>
          {t("auth.name")}
          <input type="text" value={name} onChange={(e) => setName(e.target.value)} required />
        </label>
        <label>
          {t("auth.bio")}
          <textarea value={bio} onChange={(e) => setBio(e.target.value)} />
        </label>
        <label>
          {t("auth.languagePreference")}
          <select
            value={languagePref}
            onChange={(e) => setLanguagePref(e.target.value === "ur" ? "ur" : "en")}
          >
            <option value="en">{t("auth.languageEn")}</option>
            <option value="ur">{t("auth.languageUr")}</option>
          </select>
        </label>
        <button type="submit">{t("auth.saveProfile")}</button>
      </form>

      <form onSubmit={(e) => void handleChangePassword(e)}>
        <h3>{t("auth.changePasswordHeading")}</h3>
        <label>
          {t("auth.currentPassword")}
          <input
            type="password"
            value={oldPassword}
            onChange={(e) => setOldPassword(e.target.value)}
            required
          />
        </label>
        <label>
          {t("auth.newPassword")}
          <input
            type="password"
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
        </label>
        <button type="submit">{t("auth.updatePassword")}</button>
      </form>

      <button type="button" onClick={() => void handleSignOut()}>
        {t("auth.signOut")}
      </button>

      <form onSubmit={(e) => void handleDelete(e)}>
        <h3>{t("auth.deleteAccountHeading")}</h3>
        <label>
          <input
            type="checkbox"
            checked={confirmDelete}
            onChange={(e) => setConfirmDelete(e.target.checked)}
          />
          {t("auth.confirmDelete")}
        </label>
        <button type="submit">{t("auth.deleteAccount")}</button>
      </form>
    </section>
  );
}
