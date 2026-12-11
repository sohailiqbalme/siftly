import { useState } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { Icon } from "../../components/Icon";
import type { ThemeMode } from "../../theme/tokens";
import { BrandCompact } from "./LeafMark";
import type { UserProfile } from "../../api/client";
import type { View } from "./views";

const LANDING_NAV: { view: View; labelKey: string }[] = [
  { view: "market", labelKey: "nav.market" },
  { view: "peers", labelKey: "nav.peers" },
  { view: "learn", labelKey: "nav.learn" },
  { view: "sources", labelKey: "nav.sources" },
  { view: "docs", labelKey: "nav.docs" },
];

/** Topbar (brief section 5): pill search opening the command palette,
 * EN | اردو toggle, theme toggle. The bell is honest: there is no
 * notification source, so it says Not available instead of showing a
 * fake dot or count. */
export function Topbar({
  theme,
  onToggleTheme,
  onOpenPalette,
  onNavigate,
  showBrand = false,
  landing = false,
  user = null,
}: {
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenPalette: () => void;
  onNavigate: (view: View) => void;
  showBrand?: boolean;
  landing?: boolean;
  user?: UserProfile | null;
}) {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const [bellNote, setBellNote] = useState(false);

  return (
    <header>
      <div className="topbar">
        {showBrand ? (
          <span className={landing ? undefined : "topbar-brand"}>
            <BrandCompact onHome={() => onNavigate("landing")} />
          </span>
        ) : null}
        {landing ? (
          <nav className="landing-nav" aria-label={t("nav.mainNavigation")}>
            {LANDING_NAV.map((item) => (
              <button key={item.view} type="button" onClick={() => onNavigate(item.view)}>
                {t(item.labelKey)}
              </button>
            ))}
          </nav>
        ) : null}
        <button
          type="button"
          className="search-pill"
          onClick={onOpenPalette}
          aria-label={t("shell.openSearch")}
        >
          <Icon name="search" size={18} />
          <span className="search-pill-text">{t("shell.searchPlaceholder")}</span>
          <span className="kbd-chip" aria-hidden="true">
            ⌘K
          </span>
        </button>
        <div style={{ marginInlineStart: "auto" }} className="row">
          <div className="lang-toggle" role="group" aria-label={t("auth.languagePreference")}>
            <button
              type="button"
              aria-pressed={activeLanguage === "en"}
              onClick={() => void i18n.changeLanguage("en")}
            >
              {t("shell.languageEn")}
            </button>
            <button
              type="button"
              aria-pressed={activeLanguage === "ur"}
              onClick={() => void i18n.changeLanguage("ur")}
            >
              {t("shell.languageUr")}
            </button>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={t("shell.notifications")}
            aria-expanded={bellNote}
            onClick={() => setBellNote((open) => !open)}
          >
            <Icon name="bell" size={18} />
          </button>
          {landing && user ? (
            <button
              type="button"
              className="btn-ghost"
              aria-label={t("shell.signedInAs", { name: user.name })}
              onClick={() => onNavigate("settings")}
            >
              {user.name}
            </button>
          ) : null}
          {landing && !user ? (
            <>
              <button type="button" className="btn-ghost" onClick={() => onNavigate("login")}>
                {t("shell.signIn")}
              </button>
              <button type="button" className="btn-accent" onClick={() => onNavigate("register")}>
                {t("shell.createAccount")}
              </button>
            </>
          ) : null}
          <button
            type="button"
            className="icon-btn"
            aria-label={
              theme === "light" ? t("app.switchThemeToDark") : t("app.switchThemeToLight")
            }
            title={theme === "light" ? t("app.switchThemeToDark") : t("app.switchThemeToLight")}
            onClick={onToggleTheme}
          >
            <Icon name={theme === "light" ? "moon" : "sun"} size={18} />
          </button>
        </div>
      </div>
      {bellNote ? (
        <p role="status" className="muted small" style={{ padding: "0 34px" }}>
          {t("shell.notificationsNotAvailable")}
        </p>
      ) : null}
    </header>
  );
}
