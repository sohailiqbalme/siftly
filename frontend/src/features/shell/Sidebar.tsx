import { useTranslation } from "react-i18next";
import type { UserProfile } from "../../api/client";
import { Icon, type IconName } from "../../components/Icon";
import { BrandLockup } from "./LeafMark";
import type { View } from "./views";

const DESK: { view: View; icon: IconName; labelKey: string }[] = [
  { view: "market", icon: "chart", labelKey: "nav.market" },
  { view: "peers", icon: "scale", labelKey: "nav.peers" },
  { view: "companies", icon: "building", labelKey: "nav.companies" },
  { view: "assistant", icon: "message", labelKey: "nav.assistant" },
  { view: "saved", icon: "bookmark", labelKey: "nav.saved" },
  { view: "workspace", icon: "search", labelKey: "nav.workspace" },
];

const LEARN: { view: View; icon: IconName; labelKey: string }[] = [
  { view: "learn", icon: "book", labelKey: "nav.learn" },
  { view: "sources", icon: "database", labelKey: "nav.sources" },
  { view: "docs", icon: "document", labelKey: "nav.docs" },
  { view: "settings", icon: "sliders", labelKey: "nav.settings" },
];

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

/** Forest sidebar (brief section 5): brand lockup, DESK / LEARN nav,
 * watchlist (client-state tickers; raw prices are never displayed),
 * motto, user row. No market-status card: there is no
 * honest market feed to fill it with. */
export function Sidebar({
  view,
  user,
  watchlist,
  onNavigate,
  onSelectCompany,
}: {
  view: View;
  user: UserProfile | null;
  watchlist: string[];
  onNavigate: (view: View) => void;
  onSelectCompany: (ticker: string) => void;
}) {
  const { t } = useTranslation();
  const navButton = (item: { view: View; icon: IconName; labelKey: string }) => (
    <button
      key={item.view}
      type="button"
      className="nav-item"
      aria-current={view === item.view ? "page" : undefined}
      onClick={() => onNavigate(item.view)}
    >
      <Icon name={item.icon} size={18} />
      <span className="nav-label">{t(item.labelKey)}</span>
    </button>
  );

  return (
    <aside className="sidebar">
      <BrandLockup onHome={() => onNavigate("landing")} />
      <nav className="sidebar-nav" aria-label={t("nav.mainNavigation")}>
        <p className="nav-section-label">{t("nav.desk")}</p>
        {DESK.map(navButton)}
        <p className="nav-section-label">{t("nav.watchlist")}</p>
        <div className="sidebar-watchlist">
          {watchlist.length === 0 ? (
            <p className="small" style={{ color: "var(--color-sidebar-muted)", margin: 0 }}>
              {t("shell.watchlistEmpty")}
            </p>
          ) : (
            watchlist.map((ticker) => (
              <button
                key={ticker}
                type="button"
                className="watch-row"
                onClick={() => onSelectCompany(ticker)}
              >
                <span className="watch-ticker">{ticker}</span>
                <span className="watch-price">{t("shell.watchlistPriceNotAvailable")}</span>
              </button>
            ))
          )}
          <p className="small" style={{ color: "var(--color-sidebar-muted)", margin: "8px 0 0" }}>
            {t("shell.watchlistNote")}
          </p>
        </div>
        <p className="nav-section-label">{t("nav.learn")}</p>
        {LEARN.map(navButton)}
        {user?.role === "Admin"
          ? navButton({ view: "admin", icon: "users", labelKey: "nav.admin" })
          : null}
      </nav>
      <p className="sidebar-motto">“{t("brand.motto")}”</p>
      {user ? (
        <button
          type="button"
          className="sidebar-user"
          onClick={() => onNavigate("settings")}
          aria-label={t("shell.signedInAs", { name: user.name })}
        >
          <span className="avatar-initials" aria-hidden="true">
            {initials(user.name)}
          </span>
          <span className="user-meta">
            <span className="user-name">{user.name}</span>
            <span className="user-email">{user.email}</span>
          </span>
        </button>
      ) : (
        <div className="stack" style={{ gap: 8 }}>
          <button type="button" className="btn-accent" onClick={() => onNavigate("login")}>
            {t("shell.signIn")}
          </button>
          <button type="button" className="nav-item" onClick={() => onNavigate("register")}>
            <Icon name="user" size={18} />
            <span className="nav-label">{t("shell.createAccount")}</span>
          </button>
        </div>
      )}
    </aside>
  );
}
