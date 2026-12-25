import { useEffect, useRef, useState, type MouseEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import type { UserProfile } from "../../api/client";
import { Icon } from "../../components/Icon";
import { useDialogFocus } from "../../components/useDialogFocus";
import type { ThemeMode } from "../../theme/tokens";
import { BrandMark } from "./BrandMark";
import {
  ACCOUNT_NAV_GROUP,
  PRIMARY_NAV_GROUPS,
  type MenuDestination,
  type MenuGroupConfig,
} from "./menuData";
import { NavSvg } from "./NavSvg";
import { useHeaderMenu, type MenuKey } from "./useHeaderMenu";
import { hashForView, type View } from "./views";

function destinationHref(dest: MenuDestination): string {
  return hashForView(dest.view, dest.surfaceSlug ?? null);
}

function isPlainLeftClick(event: MouseEvent): boolean {
  return !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey && event.button === 0;
}

export function SiteHeader({
  view,
  theme,
  user,
  watchlistCount,
  onToggleTheme,
  onOpenPalette,
  onNavigate,
  onOpenSurface,
  onSignOut,
}: {
  view: View;
  theme: ThemeMode;
  user: UserProfile | null;
  watchlistCount: number;
  onToggleTheme: () => void;
  onOpenPalette: () => void;
  onNavigate: (view: View) => void;
  onOpenSurface: (slug: string) => void;
  onSignOut: () => void;
}) {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const { active, root, panel, bindings, close, cancel, leave } = useHeaderMenu();
  const [categoryByGroup, setCategoryByGroup] = useState<Record<string, number>>({});
  const [renderedGroupKey, setRenderedGroupKey] = useState<MenuKey | null>(null);
  const [prevView, setPrevView] = useState<View>(view);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileGroupKey, setMobileGroupKey] = useState<MenuKey | null>(null);
  const [mobileCatIdx, setMobileCatIdx] = useState<number>(0);
  const categoryTimer = useRef<number | undefined>(undefined);
  const mobileDialogRef = useDialogFocus<HTMLDivElement>(() => setMobileOpen(false), {
    open: mobileOpen,
  });

  if (active !== null && active !== renderedGroupKey) {
    setRenderedGroupKey(active);
  }

  if (view !== prevView) {
    setPrevView(view);
    setMobileOpen(false);
    setMobileGroupKey(null);
  }

  // Clear exiting menu content after the 260ms close transition
  useEffect(() => {
    if (active !== null) return;
    const clearTimer = window.setTimeout(() => setRenderedGroupKey(null), 260);
    return () => window.clearTimeout(clearTimer);
  }, [active]);

  useEffect(() => {
    const tmr = window.setTimeout(() => close(false), 0);
    return () => window.clearTimeout(tmr);
  }, [view, close]);

  useEffect(() => {
    return () => {
      if (categoryTimer.current !== undefined) window.clearTimeout(categoryTimer.current);
    };
  }, []);

  const allGroups: MenuGroupConfig[] = user
    ? [...PRIMARY_NAV_GROUPS, ACCOUNT_NAV_GROUP]
    : PRIMARY_NAV_GROUPS;
  const activeGroup = allGroups.find((g) => g.key === (active ?? renderedGroupKey)) ?? null;
  const selectedCategoryIdx = activeGroup
    ? Math.min(categoryByGroup[activeGroup.key] ?? 0, activeGroup.categories.length - 1)
    : 0;
  const activeCategory = activeGroup?.categories[selectedCategoryIdx] ?? null;

  const activateDestination = (dest: MenuDestination, event?: MouseEvent) => {
    if (event && !isPlainLeftClick(event)) return;
    event?.preventDefault();
    close(false);
    setMobileOpen(false);
    setMobileGroupKey(null);
    if (dest.view === "workspace") {
      onOpenSurface(dest.surfaceSlug ?? "");
    } else {
      onNavigate(dest.view);
    }
  };

  const selectCategory = (groupKey: MenuKey, index: number) => {
    if (categoryTimer.current !== undefined) window.clearTimeout(categoryTimer.current);
    setCategoryByGroup((prev) => ({ ...prev, [groupKey]: index }));
  };

  const hoverCategory = (groupKey: MenuKey, index: number, pointerType: string) => {
    if (pointerType !== "mouse") return;
    if (categoryTimer.current !== undefined) window.clearTimeout(categoryTimer.current);
    categoryTimer.current = window.setTimeout(() => selectCategory(groupKey, index), 135);
  };

  const activeMobileGroup = mobileGroupKey
    ? (allGroups.find((g) => g.key === mobileGroupKey) ?? null)
    : null;

  return (
    <>
      <header className="site-header">
        <div
          ref={root as React.RefObject<HTMLDivElement>}
          className="header-inner"
          onPointerEnter={cancel}
          onPointerLeave={leave}
        >
          <BrandMark onHome={() => onNavigate("landing")} />

          <nav className="header-capsule" aria-label={t("nav.mainNavigation")}>
            {PRIMARY_NAV_GROUPS.map((group) => (
              <button
                key={group.key}
                type="button"
                className="capsule-trigger"
                {...bindings(group.key)}
              >
                <span>{t(group.labelKey)}</span>
                <NavSvg name="chevron-down" size={14} className="capsule-chevron" />
              </button>
            ))}
          </nav>

          <div className="header-tools">
            <button
              type="button"
              className="round tool-btn"
              aria-label={t("shell.openSearch")}
              title={`${t("shell.openSearch")} (/ · ⌘K)`}
              onClick={() => {
                close(false);
                onOpenPalette();
              }}
            >
              <Icon name="search" size={18} />
            </button>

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
              className="round tool-btn"
              aria-label={
                theme === "dark" ? t("app.switchThemeToLight") : t("app.switchThemeToDark")
              }
              title={theme === "dark" ? t("app.switchThemeToLight") : t("app.switchThemeToDark")}
              onClick={onToggleTheme}
            >
              <Icon name={theme === "dark" ? "sun" : "moon"} size={18} />
            </button>

            {user ? (
              <button
                type="button"
                className="plain account-trigger"
                aria-label={t("shell.signedInAs", { name: user.name })}
                {...bindings("account")}
              >
                <span className="account-name">{user.name}</span>
                <NavSvg name="chevron-down" size={14} className="capsule-chevron" />
              </button>
            ) : (
              <button
                type="button"
                className="plain signin-trigger"
                onClick={() => {
                  close(false);
                  onNavigate("login");
                }}
              >
                <span>{t("shell.signIn")}</span>
                <NavSvg name="arrow-up-right" size={15} />
              </button>
            )}

            <button
              type="button"
              className="mobile-menu-trigger round"
              aria-label={t("nav.menuLabel")}
              aria-expanded={mobileOpen}
              aria-controls="mobile-nav-sheet"
              onClick={() => {
                setMobileGroupKey(null);
                setMobileOpen((open) => !open);
              }}
            >
              <Icon name={mobileOpen ? "close" : "menu"} size={19} />
            </button>
          </div>

          <div
            ref={panel}
            id="primary-disclosure"
            className="menu-panel"
            data-open={active !== null ? "true" : "false"}
            aria-hidden={active === null}
            inert={active === null ? true : undefined}
          >
            {activeGroup && activeCategory ? (
              <div className="menu-grid">
                <div className="menu-rail">
                  <p className="tiny menu-group-label">{t(activeGroup.labelKey)}</p>
                  {activeGroup.categories.map((cat, idx) => (
                    <button
                      key={cat.id}
                      type="button"
                      className="rail-btn"
                      aria-pressed={idx === selectedCategoryIdx}
                      onClick={() => selectCategory(activeGroup.key, idx)}
                      onPointerEnter={(e) => hoverCategory(activeGroup.key, idx, e.pointerType)}
                      onPointerLeave={() => {
                        if (categoryTimer.current !== undefined) {
                          window.clearTimeout(categoryTimer.current);
                        }
                      }}
                    >
                      <NavSvg name={cat.icon} size={17} />
                      <span>{t(cat.labelKey)}</span>
                      <NavSvg name="chevron-right" size={15} className="rail-arrow" />
                    </button>
                  ))}
                  {activeGroup.key === "account" && user ? (
                    <div className="rail-account-actions">
                      <a
                        href="#/saved"
                        className="rail-quick-link"
                        onClick={(e) =>
                          activateDestination(
                            { id: "wl", labelKey: "nav.watchlist", view: "saved" },
                            e,
                          )
                        }
                      >
                        <span>
                          {t("nav.watchlist")} ({watchlistCount})
                        </span>
                        <NavSvg name="arrow-up-right" size={14} />
                      </a>
                      {user.role === "Admin" ? (
                        <a
                          href="#/admin"
                          className="rail-quick-link"
                          onClick={(e) =>
                            activateDestination(
                              { id: "adm", labelKey: "nav.admin", view: "admin" },
                              e,
                            )
                          }
                        >
                          <span>{t("nav.admin")}</span>
                          <NavSvg name="arrow-up-right" size={14} />
                        </a>
                      ) : null}
                      <button
                        type="button"
                        className="rail-signout-btn"
                        onClick={() => {
                          close(false);
                          onSignOut();
                        }}
                      >
                        {t("auth.signOut")}
                      </button>
                    </div>
                  ) : null}
                </div>

                <div className="menu-links" key={`${activeGroup.key}-${activeCategory.id}`}>
                  <p className="tiny">{t(activeCategory.labelKey)}</p>
                  <div className="menu-links-fade">
                    {activeCategory.items.map((item) => (
                      <a
                        key={item.id}
                        href={destinationHref(item)}
                        className="menu-choice"
                        onClick={(e) => activateDestination(item, e)}
                      >
                        <span>{t(item.labelKey)}</span>
                        <NavSvg name="arrow-up-right" size={16} />
                      </a>
                    ))}
                  </div>
                </div>

                <div className="menu-suggest">
                  <p className="tiny">{t("nav.guideTitle")}</p>
                  <h3>{t(activeGroup.guide.headlineKey)}</h3>
                  <a
                    href={hashForView(activeGroup.guide.view)}
                    className="menu-suggest-link"
                    onClick={(e) => {
                      if (!isPlainLeftClick(e)) return;
                      e.preventDefault();
                      close(false);
                      onNavigate(activeGroup.guide.view);
                    }}
                  >
                    <span>{t(activeGroup.guide.actionKey)}</span>
                    <NavSvg name="arrow-right" size={16} />
                  </a>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      </header>

      <div
        className="menu-veil"
        data-open={active !== null ? "true" : "false"}
        aria-hidden="true"
        onClick={() => close(false)}
      />

      {mobileOpen ? (
        <div
          className="mobile-sheet-backdrop"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileOpen(false);
          }}
        >
          <div
            ref={mobileDialogRef}
            id="mobile-nav-sheet"
            tabIndex={-1}
            className="mobile-nav-sheet"
            role="dialog"
            aria-modal="true"
            aria-label={t("nav.mainNavigation")}
          >
            <div className="spread mobile-sheet-head">
              <BrandMark
                size={32}
                onHome={() => {
                  setMobileOpen(false);
                  onNavigate("landing");
                }}
              />
              <button
                type="button"
                className="round"
                aria-label={t("common.close")}
                onClick={() => setMobileOpen(false)}
              >
                <Icon name="close" size={18} />
              </button>
            </div>

            <div className="mobile-sheet-controls">
              <button
                type="button"
                className="outline"
                onClick={() => {
                  setMobileOpen(false);
                  onOpenPalette();
                }}
              >
                <Icon name="search" size={16} />
                <span>{t("nav.search")}</span>
              </button>
              <button
                type="button"
                className="outline"
                onClick={() => void i18n.changeLanguage(activeLanguage === "en" ? "ur" : "en")}
              >
                <span>
                  {activeLanguage === "en" ? t("shell.languageUr") : t("shell.languageEn")}
                </span>
              </button>
              <button type="button" className="outline" onClick={onToggleTheme}>
                <Icon name={theme === "dark" ? "sun" : "moon"} size={16} />
                <span>{theme === "dark" ? t("common.themeLight") : t("common.themeDark")}</span>
              </button>
            </div>

            {activeMobileGroup ? (
              <div className="mobile-sheet-body">
                <button
                  type="button"
                  className="menu-choice mobile-back-btn"
                  onClick={() => setMobileGroupKey(null)}
                >
                  <span>← {t("nav.allSections")}</span>
                </button>
                <p className="tiny">{t(activeMobileGroup.labelKey)}</p>
                <div className="mobile-cat-pills" role="tablist">
                  {activeMobileGroup.categories.map((cat, idx) => (
                    <button
                      key={cat.id}
                      type="button"
                      className="pill"
                      aria-pressed={mobileCatIdx === idx}
                      onClick={() => setMobileCatIdx(idx)}
                    >
                      {t(cat.labelKey)}
                    </button>
                  ))}
                </div>
                {(
                  activeMobileGroup.categories[
                    Math.min(mobileCatIdx, activeMobileGroup.categories.length - 1)
                  ]?.items ?? []
                ).map((item) => (
                  <a
                    key={item.id}
                    href={destinationHref(item)}
                    className="menu-choice"
                    onClick={(e) => activateDestination(item, e)}
                  >
                    <span>{t(item.labelKey)}</span>
                    <NavSvg name="arrow-up-right" size={16} />
                  </a>
                ))}
              </div>
            ) : (
              <div className="mobile-sheet-body">
                {allGroups.map((group) => (
                  <button
                    key={group.key}
                    type="button"
                    className="menu-choice"
                    onClick={() => {
                      setMobileGroupKey(group.key);
                      setMobileCatIdx(0);
                    }}
                  >
                    <span>{t(group.labelKey)}</span>
                    <NavSvg name="chevron-right" size={16} />
                  </button>
                ))}
                <a
                  href="#/assistant"
                  className="menu-choice"
                  onClick={(e) =>
                    activateDestination(
                      { id: "mob-assistant", labelKey: "nav.assistant", view: "assistant" },
                      e,
                    )
                  }
                >
                  <span>{t("nav.assistant")}</span>
                  <NavSvg name="arrow-up-right" size={16} />
                </a>
                <a
                  href="#/saved"
                  className="menu-choice"
                  onClick={(e) =>
                    activateDestination(
                      { id: "mob-saved", labelKey: "nav.watchlist", view: "saved" },
                      e,
                    )
                  }
                >
                  <span>
                    {t("nav.watchlist")} ({watchlistCount})
                  </span>
                  <NavSvg name="arrow-up-right" size={16} />
                </a>
                {user ? (
                  <>
                    <a
                      href="#/settings"
                      className="menu-choice"
                      onClick={(e) =>
                        activateDestination(
                          { id: "mob-settings", labelKey: "nav.settings", view: "settings" },
                          e,
                        )
                      }
                    >
                      <span>{t("nav.settings")}</span>
                      <NavSvg name="arrow-up-right" size={16} />
                    </a>
                    <button
                      type="button"
                      className="menu-choice"
                      onClick={() => {
                        setMobileOpen(false);
                        onSignOut();
                      }}
                    >
                      <span>{t("auth.signOut")}</span>
                    </button>
                  </>
                ) : (
                  <a
                    href="#/login"
                    className="primary-cta mobile-signin-cta"
                    onClick={(e) =>
                      activateDestination(
                        { id: "mob-login", labelKey: "shell.signIn", view: "login" },
                        e,
                      )
                    }
                  >
                    <span>{t("shell.signIn")}</span>
                    <NavSvg name="arrow-up-right" size={16} />
                  </a>
                )}
              </div>
            )}
          </div>
        </div>
      ) : null}
    </>
  );
}
