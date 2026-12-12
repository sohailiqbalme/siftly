import type { RefObject } from "react";
import { useTranslation } from "react-i18next";
import type { UserProfile } from "../../api/client";
import { Icon, type IconName } from "../../components/Icon";
import type { View } from "./views";

const BOTTOM_NAV: { view: View; icon: IconName; labelKey: string }[] = [
  { view: "market", icon: "chart", labelKey: "nav.market" },
  { view: "peers", icon: "scale", labelKey: "nav.peers" },
  { view: "companies", icon: "building", labelKey: "nav.companies" },
  { view: "assistant", icon: "message", labelKey: "nav.assistant" },
];

const MORE_NAV: { view: View; labelKey: string }[] = [
  { view: "learn", labelKey: "nav.learn" },
  { view: "sources", labelKey: "nav.sources" },
  { view: "docs", labelKey: "nav.docs" },
  { view: "search", labelKey: "nav.search" },
  { view: "saved", labelKey: "nav.saved" },
  { view: "settings", labelKey: "nav.settings" },
  { view: "about", labelKey: "nav.about" },
];

/** Bottom navigation (small screens): four main views plus a More
 * menu with the rest and sign in/out. */
export function BottomNav({
  view,
  user,
  moreOpen,
  moreRef,
  goTo,
  onToggleMore,
  handleSignOut,
}: {
  view: View;
  user: UserProfile | null;
  moreOpen: boolean;
  moreRef: RefObject<HTMLDivElement | null>;
  goTo: (view: View) => void;
  onToggleMore: () => void;
  handleSignOut: () => void;
}) {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("nav.bottomNavigation")} className="bottom-nav">
      {BOTTOM_NAV.map((item) => (
        <button
          key={item.view}
          type="button"
          aria-current={view === item.view ? "page" : undefined}
          onClick={() => goTo(item.view)}
        >
          <Icon name={item.icon} size={20} /> {t(item.labelKey)}
        </button>
      ))}
      <div className="bottom-nav-more" ref={moreRef}>
        <button type="button" aria-haspopup="menu" aria-expanded={moreOpen} onClick={onToggleMore}>
          <Icon name="menu" size={20} /> {t("nav.more")}
        </button>
        {moreOpen ? (
          <div role="menu" aria-label={t("nav.more")} className="bottom-nav-more-menu">
            {MORE_NAV.map((item) => (
              <button key={item.view} type="button" role="menuitem" onClick={() => goTo(item.view)}>
                {t(item.labelKey)}
              </button>
            ))}
            {user ? (
              <button type="button" role="menuitem" onClick={handleSignOut}>
                {t("auth.signOut")}
              </button>
            ) : (
              <button type="button" role="menuitem" onClick={() => goTo("login")}>
                {t("auth.signIn")}
              </button>
            )}
          </div>
        ) : null}
      </div>
    </nav>
  );
}
