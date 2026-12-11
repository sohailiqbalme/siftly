import { useState } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import type { UserProfile } from "../../api/client";
import { Icon } from "../../components/Icon";
import type { ThemeMode } from "../../theme/tokens";
import { ProfilePanel } from "../auth/ProfilePanel";
import type { View } from "../shell/views";
import { getVoiceLanguage, setVoiceLanguage } from "./preferences";

/** Settings (brief section 7.7): profile + password + delete via the
 * real M11 endpoints (ProfilePanel), language, theme, voice language
 * and watchlist management as honest device state. */
export function SettingsScreen({
  user,
  theme,
  watchlist,
  onThemeChange,
  onRemoveWatchlist,
  onUserUpdated,
  onSignedOut,
  onNavigate,
}: {
  user: UserProfile;
  theme: ThemeMode;
  watchlist: string[];
  onThemeChange: (theme: ThemeMode) => void;
  onRemoveWatchlist: (ticker: string) => void;
  onUserUpdated: (user: UserProfile) => void;
  onSignedOut: () => void;
  onNavigate: (view: View) => void;
}) {
  const { t, i18n } = useTranslation();
  const [voiceLanguage, setVoice] = useState<"en" | "ur">(getVoiceLanguage);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const activeLanguage = normalizeLanguage(i18n.language);

  const pills = (
    labelKey: string,
    options: { value: string; labelKey: string }[],
    value: string,
    onPick: (value: string) => void,
  ) => (
    <>
      <p className="label-caps">{t(labelKey)}</p>
      <div className="choice-pills" role="group" aria-label={t(labelKey)}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={value === option.value}
            onClick={() => onPick(option.value)}
          >
            {t(option.labelKey)}
          </button>
        ))}
      </div>
    </>
  );

  return (
    <section className="screen stack" aria-label={t("settings.heading")}>
      <h1 className="screen-heading">{t("settings.heading")}</h1>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}
      {errorMessage ? <p role="alert">{errorMessage}</p> : null}
      <div className="settings-grid">
        <div className="panel">
          <ProfilePanel
            user={user}
            onUserUpdated={onUserUpdated}
            onSignedOut={onSignedOut}
            onMessage={setStatusMessage}
            onError={(err) =>
              setErrorMessage(err instanceof Error ? err.message : t("auth.genericError"))
            }
          />
        </div>
        <div className="stack">
          <div className="panel stack">
            <h2>{t("settings.preferencesHeading")}</h2>
            {pills(
              "settings.language",
              [
                { value: "en", labelKey: "auth.languageEn" },
                { value: "ur", labelKey: "auth.languageUr" },
              ],
              activeLanguage,
              (value) => void i18n.changeLanguage(value),
            )}
            {pills(
              "settings.voiceLanguage",
              [
                { value: "en", labelKey: "auth.languageEn" },
                { value: "ur", labelKey: "auth.languageUr" },
              ],
              voiceLanguage,
              (value) => {
                const language = value === "ur" ? "ur" : "en";
                setVoice(language);
                setVoiceLanguage(language);
              },
            )}
            <p className="field-hint">{t("settings.voiceNote")}</p>
            {pills(
              "settings.theme",
              [
                { value: "light", labelKey: "settings.themeLight" },
                { value: "dark", labelKey: "settings.themeDark" },
              ],
              theme,
              (value) => onThemeChange(value === "dark" ? "dark" : "light"),
            )}
            {user.role === "Admin" ? (
              <button type="button" className="btn-ghost" onClick={() => onNavigate("admin")}>
                <Icon name="users" size={18} /> {t("settings.adminLink")}
              </button>
            ) : null}
          </div>
          <div className="panel stack">
            <h2>{t("settings.watchlistHeading")}</h2>
            <p className="muted small">{t("settings.watchlistNote")}</p>
            {watchlist.length === 0 ? (
              <p role="status" className="muted">
                {t("settings.watchlistEmpty")}
              </p>
            ) : (
              <ul style={{ listStyle: "none", margin: 0, padding: 0 }} className="stack">
                {watchlist.map((ticker) => (
                  <li key={ticker} className="row-between">
                    <strong>{ticker}</strong>
                    <span className="muted small">{t("shell.watchlistPriceNotAvailable")}</span>
                    <button
                      type="button"
                      className="btn-ghost"
                      aria-label={t("settings.remove", { ticker })}
                      onClick={() => onRemoveWatchlist(ticker)}
                    >
                      <Icon name="trash" size={16} /> {t("saved.delete")}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
