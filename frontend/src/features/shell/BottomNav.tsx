import { useRef, type KeyboardEvent, type RefObject } from "react";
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
 * menu with the rest and sign in/out. In the open menu, ArrowDown /
 * ArrowUp cycle the items, Home / End jump to the ends, and Escape
 * closes the menu and returns focus to the More button. */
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
  const moreButtonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const onMoreKeyDown = (event: KeyboardEvent) => {
    if (!moreOpen) return;
    if (event.key === "Escape") {
      event.preventDefault();
      onToggleMore();
      moreButtonRef.current?.focus();
      return;
    }
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const items = Array.from(
      menuRef.current?.querySelectorAll<HTMLElement>("[role='menuitem']") ?? [],
    );
    if (items.length === 0) return;
    event.preventDefault();
    const current = items.indexOf(document.activeElement as HTMLElement);
    let next: number;
    if (event.key === "Home") next = 0;
    else if (event.key === "End") next = items.length - 1;
    else if (event.key === "ArrowDown") next = current < 0 ? 0 : (current + 1) % items.length;
    else next = current < 0 ? items.length - 1 : (current - 1 + items.length) % items.length;
    items[next].focus();
  };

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
        <button
          ref={moreButtonRef}
          type="button"
          aria-haspopup="menu"
          aria-expanded={moreOpen}
          onClick={onToggleMore}
          onKeyDown={onMoreKeyDown}
        >
          <Icon name="menu" size={20} /> {t("nav.more")}
        </button>
        {moreOpen ? (
          <div
            ref={menuRef}
            role="menu"
            aria-label={t("nav.more")}
            className="bottom-nav-more-menu"
          >
            {MORE_NAV.map((item) => (
              <button
                key={item.view}
                type="button"
                role="menuitem"
                onClick={() => goTo(item.view)}
                onKeyDown={onMoreKeyDown}
              >
                {t(item.labelKey)}
              </button>
            ))}
            {user ? (
              <button
                type="button"
                role="menuitem"
                onClick={handleSignOut}
                onKeyDown={onMoreKeyDown}
              >
                {t("auth.signOut")}
              </button>
            ) : (
              <button
                type="button"
                role="menuitem"
                onClick={() => goTo("login")}
                onKeyDown={onMoreKeyDown}
              >
                {t("auth.signIn")}
              </button>
            )}
          </div>
        ) : null}
      </div>
    </nav>
  );
}
