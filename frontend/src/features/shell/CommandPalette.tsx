import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { searchCompaniesV3, type UserProfile } from "../../api/client";
import type { SearchResult } from "../../api/types";
import { Icon, type IconName } from "../../components/Icon";
import { useDialogFocus } from "../../components/useDialogFocus";
import type { View } from "./views";
import { WORKSPACE_SURFACES } from "./workspace/surfaces";

const PAGES: { view: View; icon: IconName; labelKey: string }[] = [
  { view: "market", icon: "chart", labelKey: "nav.market" },
  { view: "peers", icon: "scale", labelKey: "nav.peers" },
  { view: "companies", icon: "building", labelKey: "nav.companies" },
  { view: "assistant", icon: "message", labelKey: "nav.assistant" },
  { view: "saved", icon: "bookmark", labelKey: "nav.saved" },
  { view: "learn", icon: "book", labelKey: "nav.learn" },
  { view: "sources", icon: "database", labelKey: "nav.sources" },
  { view: "docs", icon: "document", labelKey: "nav.docs" },
  { view: "search", icon: "search", labelKey: "nav.search" },
  { view: "settings", icon: "sliders", labelKey: "nav.settings" },
  { view: "about", icon: "home", labelKey: "nav.about" },
];

type Item =
  | { kind: "company"; result: SearchResult }
  | { kind: "page"; view: View; icon: IconName; labelKey: string }
  | { kind: "tool"; slug: string; title: string }
  | { kind: "ask"; question: string };

function itemKey(item: Item): string {
  if (item.kind === "company") return `company-${item.result.ticker}`;
  if (item.kind === "page") return `page-${item.view}`;
  if (item.kind === "tool") return `tool-${item.slug}`;
  return "ask";
}

/**
 * FE-06 Search & Command modal: categorized company, page, and permitted tool
 * matches, real error + retry state, keyboard navigation, and focus restoration.
 */
export function CommandPalette({
  user = null,
  onClose,
  onNavigate,
  onOpenSurface,
  onSelectCompany,
  onAsk,
}: {
  user?: UserProfile | null;
  onClose: () => void;
  onNavigate: (view: View) => void;
  onOpenSurface?: (slug: string) => void;
  onSelectCompany: (ticker: string) => void;
  onAsk: (question: string) => void;
}) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const [companyResults, setCompanyResults] = useState<{ query: string; results: SearchResult[] }>({
    query: "",
    results: [],
  });
  const [searching, setSearching] = useState(false);
  const [searchErrorQuery, setSearchErrorQuery] = useState<string | null>(null);
  const [searchAttempt, setSearchAttempt] = useState(0);
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const dialogRef = useDialogFocus<HTMLDivElement>(onClose, { initialFocusRef: inputRef });

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      return;
    }
    let live = true;
    const timer = setTimeout(() => {
      setSearching(true);
      void searchCompaniesV3(trimmed, null)
        .then(({ results }) => {
          if (!live) return;
          setCompanyResults({ query: trimmed, results: results.slice(0, 6) });
          setSearchErrorQuery(null);
        })
        .catch(() => {
          if (!live) return;
          setCompanyResults({ query: trimmed, results: [] });
          setSearchErrorQuery(trimmed);
        })
        .finally(() => {
          if (live) setSearching(false);
        });
    }, 250);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [query, searchAttempt]);

  const items = useMemo<Item[]>(() => {
    const trimmed = query.trim().toLowerCase();
    const pages = PAGES.filter(
      (page) => trimmed === "" || t(page.labelKey).toLowerCase().includes(trimmed),
    ).map<Item>((page) => ({ kind: "page", ...page }));
    const currentCompanies = companyResults.query === query.trim() ? companyResults.results : [];
    const companyItems = currentCompanies.map<Item>((result) => ({ kind: "company", result }));
    const tools =
      trimmed.length >= 2 && onOpenSurface
        ? WORKSPACE_SURFACES.filter((surface) => {
            if (surface.access === "admin" && user?.role !== "Admin") return false;
            const title = t(`workspace.surfaces.${surface.slug}.title`).toLowerCase();
            return title.includes(trimmed) || surface.slug.includes(trimmed);
          })
            .slice(0, 5)
            .map<Item>((surface) => ({
              kind: "tool",
              slug: surface.slug,
              title: t(`workspace.surfaces.${surface.slug}.title`),
            }))
        : [];
    const ask: Item[] = query.trim().length >= 3 ? [{ kind: "ask", question: query.trim() }] : [];
    return [...companyItems, ...pages, ...tools, ...ask];
  }, [companyResults, query, t, user, onOpenSurface]);

  const activeIndex = Math.min(active, Math.max(items.length - 1, 0));
  const searchFailed = searchErrorQuery !== null && searchErrorQuery === query.trim();

  const choose = (item: Item) => {
    onClose();
    if (item.kind === "company") onSelectCompany(item.result.ticker);
    else if (item.kind === "page") onNavigate(item.view);
    else if (item.kind === "tool") onOpenSurface?.(item.slug);
    else onAsk(item.question);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((current) => (items.length === 0 ? 0 : (current + 1) % items.length));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((current) =>
        items.length === 0 ? 0 : (current - 1 + items.length) % items.length,
      );
    } else if (event.key === "Enter" && items[activeIndex]) {
      event.preventDefault();
      choose(items[activeIndex]);
    }
  };

  return (
    <div
      className="command-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        className="command-palette"
        role="dialog"
        aria-modal="true"
        aria-label={t("command.label")}
      >
        <div className="row-between">
          <span className="kicker">{t("command.label")}</span>
        </div>

        <input
          ref={inputRef}
          type="text"
          className="command-input"
          value={query}
          placeholder={t("command.placeholder")}
          aria-label={t("shell.openSearch")}
          role="combobox"
          aria-expanded="true"
          aria-controls="command-listbox"
          aria-activedescendant={
            items[activeIndex] ? `command-option-${itemKey(items[activeIndex])}` : undefined
          }
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
        />

        {searching ? (
          <p role="status" className="muted small">
            {t("common.loading")}
          </p>
        ) : null}

        {searchFailed && !searching ? (
          <div className="row-between">
            <p role="alert" className="muted small">
              {t("command.searchError")}
            </p>
            <button
              type="button"
              className="pill"
              onClick={() => setSearchAttempt((count) => count + 1)}
            >
              {t("common.retry")}
            </button>
          </div>
        ) : null}

        <ul
          className="command-list"
          id="command-listbox"
          role="listbox"
          aria-label={t("command.label")}
        >
          {items.length === 0 && !searching && !searchFailed ? (
            <li className="muted small">{t("command.noResults")}</li>
          ) : (
            items.map((item, index) => {
              const id = `command-option-${itemKey(item)}`;
              return (
                <li
                  key={id}
                  id={id}
                  role="option"
                  aria-selected={index === activeIndex}
                  className="command-item"
                  onMouseEnter={() => setActive(index)}
                  onClick={() => choose(item)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      choose(item);
                    }
                  }}
                >
                  {item.kind === "company" ? (
                    <>
                      <Icon name="building" size={16} />
                      <span>
                        <strong>{item.result.ticker}</strong> — {item.result.name}
                      </span>
                    </>
                  ) : item.kind === "page" ? (
                    <>
                      <Icon name={item.icon} size={16} />
                      <span>{t(item.labelKey)}</span>
                    </>
                  ) : item.kind === "tool" ? (
                    <>
                      <Icon name="sliders" size={16} />
                      <span>{item.title}</span>
                    </>
                  ) : (
                    <>
                      <Icon name="message" size={16} />
                      <span>{t("command.askAssistant", { question: item.question })}</span>
                    </>
                  )}
                </li>
              );
            })
          )}
        </ul>

        <div className="row-between">
          <p className="muted small" style={{ margin: 0 }}>
            {t("command.hint")}
          </p>
          <button type="button" className="btn-ghost" onClick={onClose}>
            {t("command.close")}
          </button>
        </div>
      </div>
    </div>
  );
}
