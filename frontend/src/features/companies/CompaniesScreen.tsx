import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, listCompanies } from "../../api/client";
import type { CompanyListItem } from "../../api/types";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/** Companies list: real candidate companies from the backend, grouped
 * by sector. Raw prices are not shown (free-provider terms); price
 * figures live on the company page. */
export function CompaniesScreen({
  onSelectCompany,
}: {
  onSelectCompany: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [companies, setCompanies] = useState<CompanyListItem[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [query, setQuery] = useState("");
  const [sector, setSector] = useState<string | null>(null);
  const [sortBy, setSortBy] = useState<"name" | "ticker">("name");

  useEffect(() => {
    let active = true;
    void listCompanies()
      .then((items) => {
        if (active) setCompanies(items);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
          );
        }
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const sectors = useMemo(
    () => [...new Set((companies ?? []).map((company) => company.sector))].sort(),
    [companies],
  );
  const bySector = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const groups = new Map<string, CompanyListItem[]>();
    for (const company of companies ?? []) {
      if (sector !== null && company.sector !== sector) continue;
      if (
        needle !== "" &&
        !company.ticker.toLowerCase().includes(needle) &&
        !company.name.toLowerCase().includes(needle)
      ) {
        continue;
      }
      const group = groups.get(company.sector) ?? [];
      group.push(company);
      groups.set(company.sector, group);
    }
    for (const items of groups.values()) {
      items.sort((a, b) =>
        sortBy === "ticker" ? a.ticker.localeCompare(b.ticker) : a.name.localeCompare(b.name),
      );
    }
    return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [companies, query, sector, sortBy]);
  const visibleCount = bySector.reduce((total, [, items]) => total + items.length, 0);
  const filtersActive = query.trim() !== "" || sector !== null;
  const clearFilters = () => {
    setQuery("");
    setSector(null);
  };

  return (
    <section className="screen stack" aria-label={t("companies.heading")}>
      <div>
        <h1 className="screen-heading">{t("companies.heading")}</h1>
        <p className="muted">{t("companies.subheading")}</p>
        <p className="muted small">{t("tape.priceNotAvailable")}</p>
      </div>
      <div className="field">
        <label htmlFor="companies-search">{t("companies.searchLabel")}</label>
        <input
          id="companies-search"
          type="search"
          value={query}
          placeholder={t("companies.searchPlaceholder")}
          maxLength={120}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>
      {sectors.length > 0 ? (
        <div className="pill-row">
          <button
            type="button"
            className="pill"
            aria-pressed={sector === null}
            onClick={() => setSector(null)}
          >
            {t("companies.allSectors")}
          </button>
          {sectors.map((sectorName) => (
            <button
              key={sectorName}
              type="button"
              className="pill"
              aria-pressed={sector === sectorName}
              onClick={() => setSector(sectorName)}
            >
              {sectorName}
            </button>
          ))}
        </div>
      ) : null}
      {companies !== null && companies.length > 0 && !error ? (
        <div className="row">
          <p role="status" className="muted small">
            {t("companies.resultsCount", { count: visibleCount })}
          </p>
          <p className="muted small">
            {t("companies.showing", { shown: visibleCount, total: companies.length })}
          </p>
          <label className="ws-field">
            <span>{t("companies.sortLabel")}</span>
            <select
              value={sortBy}
              onChange={(event) => setSortBy(event.target.value as "name" | "ticker")}
            >
              <option value="name">{t("companies.sortName")}</option>
              <option value="ticker">{t("companies.sortTicker")}</option>
            </select>
          </label>
          {filtersActive ? (
            <button type="button" className="pill" onClick={clearFilters}>
              {t("companies.clearFilters")}
            </button>
          ) : null}
        </div>
      ) : null}
      {error ? (
        <ErrorState
          message={`${t("companies.error")} ${error.displayMessage((key: string) => t(key), i18n.language)}`}
          requestId={error.requestId !== "-" ? error.requestId : undefined}
          retryLabel={t("common.retry")}
          error={error}
          waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
          retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
          onRetry={() => {
            setError(null);
            setCompanies(null);
            setAttempt((count) => count + 1);
          }}
        />
      ) : companies === null ? (
        <LoadingSkeleton lines={4} label={t("companies.loading")} />
      ) : companies.length === 0 ? (
        <EmptyState
          message={t("companies.empty")}
          actionLabel={t("common.retry")}
          onAction={() => {
            setCompanies(null);
            setAttempt((count) => count + 1);
          }}
        />
      ) : bySector.length === 0 ? (
        <EmptyState
          message={t("companies.noMatch")}
          actionLabel={t("companies.clearFilters")}
          onAction={clearFilters}
        />
      ) : (
        bySector.map(([sector, items]) => (
          <div key={sector} className="panel stack">
            <h2>{sector}</h2>
            <div className="pill-row">
              {items.map((company) => (
                <button
                  key={company.ticker}
                  type="button"
                  className="pill"
                  aria-label={t("companies.open", { ticker: company.ticker })}
                  onClick={() => onSelectCompany(company.ticker)}
                >
                  <strong>{company.ticker}</strong>
                  {company.name !== company.ticker ? <span>{company.name}</span> : null}
                </button>
              ))}
            </div>
          </div>
        ))
      )}
    </section>
  );
}
