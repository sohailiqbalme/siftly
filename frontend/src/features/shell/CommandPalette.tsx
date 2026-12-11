import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { searchCompaniesV3 } from "../../api/client";
import type { SearchResult } from "../../api/types";
import { Icon, type IconName } from "../../components/Icon";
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

/** Command palette (brief section 5): real company search, page jumps,
 * ask the assistant. Keyboard navigable; Esc closes. */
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
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      return;
    }
    let live = true;
    const timer = setTimeout(() => {
      setSearching(true);
      void searchCompaniesV3(trimmed, null)
        .then((results) => {
          if (live) setCompanyResults({ query: trimmed, results: results.slice(0, 6) });
        })
        .catch(() => {
          if (live) setCompanyResults({ query: trimmed, results: [] });
        })
        .finally(() => {
          if (live) setSearching(false);
        });
    }, 250);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [query]);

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

  const choose = (item: Item) => {
    onClose();
    if (item.kind === "company") onSelectCompany(item.result.ticker);
    else if (item.kind === "page") onNavigate(item.view);
    else onAsk(item.question);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index) => Math.min(index + 1, items.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => Math.max(index - 1, 0));
    } else if (event.key === "Enter" && items[active]) {
      event.preventDefault();
      choose(items[active]);
    }
  };

  return (
    <div className="command-backdrop">
      <div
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
        <ul className="command-list">
          {items.map((item, index) => {
            const key =
              item.kind === "company"
                ? `company-${item.result.ticker}`
                : item.kind === "page"
                  ? `page-${item.view}`
                  : "ask";
            return (
              <li key={key}>
                <button
                  type="button"
                  className="command-item"
                  data-active={index === active}
                  onMouseEnter={() => setActive(index)}
                  onClick={() => choose(item)}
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
                </button>
              </li>
            );
          })}
        </ul>
        {items.length === 0 && !searching ? (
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
