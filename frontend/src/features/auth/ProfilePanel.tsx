import { useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import {
  MIN_PASSWORD_LENGTH,
  changeOwnPassword,
  deleteOwnAccount,
  logoutAccount,
  updateOwnProfile,
  type UserProfile,
} from "../../api/client";
import { useDialogFocus } from "../../components/useDialogFocus";
import { ApiKeysPanel } from "./ApiKeysPanel";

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
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savedMessage, setSavedMessage] = useState("");
  const [changingPassword, setChangingPassword] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [deleting, setDeleting] = useState(false);
  // Least destructive choice first: Cancel, not the delete button.
  const cancelDeleteRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useDialogFocus<HTMLDivElement>(() => setDeleteModalOpen(false), {
    open: deleteModalOpen,
    initialFocusRef: cancelDeleteRef,
  });

  const handleSaveProfile = async (event: FormEvent) => {
    event.preventDefault();
    if (savingProfile) {
      return;
    }
    setSavingProfile(true);
    try {
      const updated = await updateOwnProfile({
        name,
        bio,
        language_preference: languagePref,
      });
      setSavedMessage(t("auth.profileSaved"));
      onUserUpdated(updated);
      void i18n.changeLanguage(updated.language_preference);
    } catch (err) {
      onError(err);
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (event: FormEvent) => {
    event.preventDefault();
    if (changingPassword) {
      return;
    }
    setChangingPassword(true);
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
    } finally {
      setChangingPassword(false);
    }
  };

  const handleSignOut = async () => {
    if (signingOut) {
      return;
    }
    setSigningOut(true);
    try {
      const res = await logoutAccount();
      onMessage(isUrdu ? res.message_ur : res.message);
      onSignedOut();
    } catch (err) {
      onError(err);
    } finally {
      setSigningOut(false);
    }
  };

  const handleDelete = async (event: FormEvent) => {
    event.preventDefault();
    if (!confirmDelete) {
      onMessage(t("auth.deleteConfirmRequired"));
      return;
    }
    if (deleting) {
      return;
    }
    setDeleting(true);
    try {
      const res = await deleteOwnAccount(true);
      onMessage(isUrdu ? res.message_ur : res.message);
      onSignedOut();
    } catch (err) {
      onError(err);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <section>
      <h2 className="screen-heading">{t("auth.profileHeading")}</h2>
      <p>
        {t("auth.email")}: {user.email} (
        {user.email_verified ? t("auth.emailVerifiedYes") : t("auth.emailVerifiedNo")})
      </p>
      <p>
        {t("auth.role")}: {user.role === "Admin" ? t("auth.roleAdmin") : t("auth.roleUser")}
      </p>
      <p>
        <small>{t("auth.storageRule")}</small>
      </p>

      <form onSubmit={(e) => void handleSaveProfile(e)}>
        {savedMessage ? <p role="status">{savedMessage}</p> : null}
        <label>
          {t("auth.name")}
          <input
            type="text"
            name="name"
            autoComplete="name"
            value={name}
            maxLength={120}
            onChange={(e) => {
              setSavedMessage("");
              setName(e.target.value);
            }}
            required
          />
        </label>
        <label>
          {t("auth.bio")}
          <textarea
            name="bio"
            value={bio}
            onChange={(e) => {
              setSavedMessage("");
              setBio(e.target.value);
            }}
          />
        </label>
        <label>
          {t("auth.languagePreference")}
          <select
            name="language_preference"
            value={languagePref}
            onChange={(e) => {
              setSavedMessage("");
              setLanguagePref(e.target.value === "ur" ? "ur" : "en");
            }}
          >
            <option value="en">{t("auth.languageEn")}</option>
            <option value="ur">{t("auth.languageUr")}</option>
          </select>
        </label>
        <button type="submit" disabled={savingProfile}>
          {savingProfile ? t("auth.pleaseWait") : t("auth.saveProfile")}
        </button>
      </form>

      <form onSubmit={(e) => void handleChangePassword(e)}>
        <h3>{t("auth.changePasswordHeading")}</h3>
        <p className="muted">{t("auth.sessionsNote")}</p>
        <label>
          {t("auth.currentPassword")}
          <input
            type="password"
            name="current-password"
            autoComplete="current-password"
            value={oldPassword}
            maxLength={256}
            onChange={(e) => setOldPassword(e.target.value)}
            required
          />
        </label>
        <label>
          {t("auth.newPassword")}
          <input
            type="password"
            name="new-password"
            autoComplete="new-password"
            minLength={MIN_PASSWORD_LENGTH}
            maxLength={256}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            aria-describedby="profile-password-hint"
            required
          />
        </label>
        <p id="profile-password-hint">{t("auth.passwordMinHint", { min: MIN_PASSWORD_LENGTH })}</p>
        <button type="submit" disabled={changingPassword}>
          {changingPassword ? t("auth.pleaseWait") : t("auth.updatePassword")}
        </button>
      </form>

      <button type="button" onClick={() => void handleSignOut()} disabled={signingOut}>
        {signingOut ? t("auth.pleaseWait") : t("auth.signOut")}
      </button>

      <div className="panel danger-zone stack">
        <ApiKeysPanel />
        <h3>{t("auth.deleteAccountHeading")}</h3>
        <p className="muted small">{t("settings.deleteNote")}</p>
        <button
          type="button"
          className="btn-danger"
          onClick={() => setDeleteModalOpen(true)}
          disabled={deleting}
        >
          {t("auth.deleteAccount")}
        </button>
      </div>

      {deleteModalOpen ? (
        <div className="command-backdrop">
          <div
            ref={dialogRef}
            tabIndex={-1}
            className="modal-glass stack"
            role="dialog"
            aria-modal="true"
            aria-label={t("settings.deleteConfirmTitle")}
          >
            <h3>{t("settings.deleteConfirmTitle")}</h3>
            <p className="muted">{t("settings.deleteConfirmBody")}</p>
            <form onSubmit={(e) => void handleDelete(e)}>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  name="confirm-delete"
                  checked={confirmDelete}
                  onChange={(e) => setConfirmDelete(e.target.checked)}
                />
                {t("auth.confirmDelete")}
              </label>
              <div className="row">
                <button
                  ref={cancelDeleteRef}
                  type="button"
                  className="btn-ghost"
                  onClick={() => setDeleteModalOpen(false)}
                >
                  {t("settings.cancel")}
                </button>
                <button type="submit" className="btn-danger" disabled={deleting || !confirmDelete}>
                  {deleting ? t("auth.pleaseWait") : t("auth.deleteAccount")}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </section>
  );
}
