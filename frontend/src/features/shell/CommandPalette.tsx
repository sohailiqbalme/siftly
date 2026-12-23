import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { searchCompaniesV3 } from "../../api/client";
import type { SearchResult } from "../../api/types";
import { Icon, type IconName } from "../../components/Icon";
import { useDialogFocus } from "../../components/useDialogFocus";
import type { View } from "./views";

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
  | { kind: "ask"; question: string };

function itemKey(item: Item): string {
  return item.kind === "company"
    ? `company-${item.result.ticker}`
    : item.kind === "page"
      ? `page-${item.view}`
      : "ask";
}

/** Command palette (brief section 5): real company search, page jumps,
 * ask the assistant. A modal dialog whose search box is a combobox:
 * focus stays in the box, arrow keys move the active option
 * (aria-activedescendant), Enter chooses it, Esc closes. A failed
 * company search is its own error state with Retry, never shown as
 * "no results". */
export function CommandPalette({
  onClose,
  onNavigate,
  onSelectCompany,
  onAsk,
}: {
  onClose: () => void;
  onNavigate: (view: View) => void;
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
    const ask: Item[] = query.trim().length >= 3 ? [{ kind: "ask", question: query.trim() }] : [];
    return [...companyItems, ...pages, ...ask];
  }, [companyResults, query, t]);

  // Company results arrive after the query changes, so the stored index
  // can point past the current list; always read it clamped.
  const activeIndex = Math.min(active, Math.max(items.length - 1, 0));
  const searchFailed = searchErrorQuery !== null && searchErrorQuery === query.trim();

  const choose = (item: Item) => {
    onClose();
    if (item.kind === "company") onSelectCompany(item.result.ticker);
    else if (item.kind === "page") onNavigate(item.view);
    else onAsk(item.question);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    // Escape is handled by useDialogFocus (close + focus restore).
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive(Math.min(activeIndex + 1, items.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive(Math.max(activeIndex - 1, 0));
    } else if (event.key === "Enter" && items[activeIndex]) {
      event.preventDefault();
      choose(items[activeIndex]);
    }
  };

  return (
    <div className="command-backdrop">
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="command-palette"
        role="dialog"
        aria-modal="true"
        aria-label={t("command.label")}
      >
        <label className="visually-hidden" htmlFor="command-input">
          {t("shell.openSearch")}
        </label>
        <input
          id="command-input"
          ref={inputRef}
          type="search"
          role="combobox"
          aria-expanded={items.length > 0}
          aria-controls="command-listbox"
          aria-activedescendant={
            items.length > 0 ? `command-option-${itemKey(items[activeIndex])}` : undefined
          }
          aria-autocomplete="list"
          value={query}
          placeholder={t("command.placeholder")}
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
          }}
          autoComplete="off"
          onKeyDown={onKeyDown}
        />
        {searching ? (
          <p role="status" className="muted small" style={{ marginTop: 10 }}>
            {t("command.searching")}
          </p>
        ) : null}
        {searchFailed && !searching ? (
          <div role="alert" className="small" style={{ marginTop: 10 }}>
            <p className="muted">{t("command.searchError")}</p>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                setSearchErrorQuery(null);
                setSearchAttempt((count) => count + 1);
                inputRef.current?.focus();
              }}
            >
              {t("common.retry")}
            </button>
          </div>
        ) : null}
        <ul
          className="command-list"
          role="listbox"
          id="command-listbox"
          aria-label={t("command.label")}
        >
          {items.map((item, index) => (
            <li
              key={itemKey(item)}
              id={`command-option-${itemKey(item)}`}
              role="option"
              aria-selected={index === activeIndex}
              className="command-item"
              data-active={index === activeIndex}
              style={{ cursor: "pointer" }}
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
                  <Icon name="building" size={18} />
                  <span>
                    <strong>{item.result.ticker}</strong> {item.result.name}
                  </span>
                  <span className="command-hint">{item.result.sector}</span>
                </>
              ) : item.kind === "page" ? (
                <>
                  <Icon name={item.icon} size={18} />
                  <span>{t(item.labelKey)}</span>
                  <span className="command-hint">{t("command.pages")}</span>
                </>
              ) : (
                <>
                  <Icon name="message" size={18} />
                  <span>{t("command.askAssistant", { question: item.question })}</span>
                </>
              )}
            </li>
          ))}
        </ul>
        {items.length === 0 && !searching && !searchFailed ? (
          <p role="status" className="muted small" style={{ marginTop: 10 }}>
            {t("command.noResults")}
          </p>
        ) : null}
        <p className="muted small" style={{ marginTop: 10 }}>
          {t("command.hint")}
        </p>
        <button type="button" className="btn-ghost" onClick={onClose}>
          {t("command.close")}
        </button>
      </div>
    </div>
  );
}
