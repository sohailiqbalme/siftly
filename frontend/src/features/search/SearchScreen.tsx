import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { localizedSearchNotice } from "@siftly/shared";
import {
  ApiError,
  listCompanies,
  searchCompaniesV3,
  searchVerifiedCompanies,
} from "../../api/client";
import type { SearchResult } from "../../api/types";
import { Icon } from "../../components/Icon";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  RateLimitedState,
} from "../../components/ScreenStates";

const SEARCH_DEBOUNCE_MS = 300;

/**
 * Search (v3 Screen 5): find a company by name or ticker, filter by
 * sector, and optionally keep only companies with a built verified
 * report. No ingest form: the screen never starts an ingestion, and the
 * figure line is null today, so each result row says figures are not
 * available for it (decision D74: the full figure line needs a batch
 * endpoint).
 */
export function SearchScreen({ onSelectCompany }: { onSelectCompany: (ticker: string) => void }) {
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [sector, setSector] = useState<string | null>(null);
  const [sectors, setSectors] = useState<string[]>([]);
  const [sectorsError, setSectorsError] = useState(false);
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [results, setResults] = useState<SearchResult[] | null>(null);
  /** Bilingual degraded-search notice from the last search (BUG-02):
   * set only when the backend says part of the search could not be
   * checked, so the results below may be incomplete. */
  const [searchNotice, setSearchNotice] = useState<{
    notice: string | null;
    noticeUr: string | null;
    state?: string;
  } | null>(null);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const timerRef = useRef<number | undefined>(undefined);
  const requestRef = useRef(0);
  /** Cancels the search the user has already typed past. */
  const abortRef = useRef<AbortController | null>(null);
  const [emptyHint, setEmptyHint] = useState(false);

  // Sector pills come from the candidate list (the sectors the backend
  // knows). A failed load only means no pills; search still works.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const companies = await listCompanies();
        if (!active) return;
        const seen: string[] = [];
        for (const company of companies) {
          if (!seen.includes(company.sector)) {
            seen.push(company.sector);
          }
        }
        setSectors(seen);
      } catch {
        if (active) {
          setSectors([]);
          setSectorsError(true);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const runSearch = useCallback(
    async (searchQuery: string, searchSector: string | null, onlyVerified: boolean) => {
      const trimmed = searchQuery.trim();
      // Whatever was in flight is stale now: cancel it so it cannot
      // land after (or rate-limit) the newer search.
      abortRef.current?.abort();
      abortRef.current = null;
      if (trimmed === "") {
        setResults(null);
        setSearchNotice(null);
        setSearched(false);
        setError(null);
        setLoading(false);
        return;
      }
      const controller = new AbortController();
      abortRef.current = controller;
      const requestId = (requestRef.current += 1);
      setLoading(true);
      setError(null);
      // The previous search's notice does not describe this one.
      setSearchNotice(null);
      try {
        // Verified-only reuses the one search and checks at most the
        // first 10 matches for a built report (decision D74: no batch
        // endpoint exists yet); it never re-searches per row.
        const outcome = onlyVerified
          ? await searchVerifiedCompanies(trimmed, searchSector, controller.signal)
          : await searchCompaniesV3(trimmed, searchSector, controller.signal);
        if (requestRef.current !== requestId) return;
        setResults(outcome.results);
        setSearchNotice({
          notice: outcome.notice,
          noticeUr: outcome.noticeUr,
          state: outcome.state,
        });
        setSearched(true);
      } catch (err) {
        if (controller.signal.aborted) return;
        if (requestRef.current !== requestId) return;
        setResults(null);
        setSearchNotice(null);
        setSearched(true);
        setError(
          err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
        );
      } finally {
        if (requestRef.current === requestId) {
          setLoading(false);
        }
      }
    },
    [],
  );

  // Debounced search: typing, picking a sector or toggling the filter
  // waits 300ms before calling the backend.
  useEffect(() => {
    // A changed query/filter makes any in-flight search stale at once,
    // not only when the debounced replacement starts.
    abortRef.current?.abort();
    timerRef.current = window.setTimeout(() => {
      void runSearch(query, sector, verifiedOnly);
    }, SEARCH_DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timerRef.current);
    };
  }, [query, sector, verifiedOnly, runSearch]);

  // Leaving the screen cancels any search still in flight.
  useEffect(() => () => abortRef.current?.abort(), []);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    window.clearTimeout(timerRef.current);
    if (query.trim() === "") {
      // Explain instead of a silently disabled button.
      setEmptyHint(true);
      document.getElementById("search-query")?.focus();
      return;
    }
    setEmptyHint(false);
    void runSearch(query, sector, verifiedOnly);
  };

  const handleClear = () => {
    window.clearTimeout(timerRef.current);
    setQuery("");
    setSector(null);
    setVerifiedOnly(false);
    setResults(null);
    setSearchNotice(null);
    setSearched(false);
    setError(null);
    setEmptyHint(false);
  };

  const catalogue = t("docs.formulas", { returnObjects: true }) as unknown as {
    id: string;
    name: string;
    measures: string;
    formula: string;
  }[];
  const needle = query.trim().toLowerCase();
  const formulaMatches =
    needle.length < 2
      ? []
      : catalogue
          .filter(
            (item) =>
              item.name.toLowerCase().includes(needle) ||
              item.measures.toLowerCase().includes(needle) ||
              item.id.toLowerCase().includes(needle),
          )
          .slice(0, 8);

  const handleRetry = () => {
    void runSearch(query, sector, verifiedOnly);
  };

  // Current language's notice, falling back to the other language;
  // null when the backend sent neither (the search ran in full).
  const noticeText = searchNotice
    ? localizedSearchNotice(searchNotice.notice, searchNotice.noticeUr, i18n.language)
    : null;

  return (
    <section className="screen" aria-label={t("search.heading")}>
      <div className="page-head">
        <h1 className="screen-heading">
          <Icon name="search" /> {t("search.heading")}
        </h1>
      </div>
      <form onSubmit={handleSubmit} className="glass-panel stack">
        <div className="field">
          <label htmlFor="search-query">{t("search.label")}</label>
          <input
            id="search-query"
            type="search"
            value={query}
            placeholder={t("search.placeholder")}
            maxLength={120}
            aria-describedby={emptyHint ? "search-empty-hint" : undefined}
            onChange={(event) => {
              setQuery(event.target.value);
              if (event.target.value.trim() !== "") setEmptyHint(false);
            }}
          />
          {emptyHint ? (
            <p id="search-empty-hint" role="status" className="muted small">
              {t("search.emptyQueryHint")}
            </p>
          ) : null}
        </div>
        <div className="row">
          <button type="submit" className="btn-accent">
            {t("search.button")}
          </button>
          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={verifiedOnly}
              onChange={(event) => setVerifiedOnly(event.target.checked)}
            />{" "}
            {t("search.verifiedOnly")}
          </label>
        </div>
      </form>

      {sectors.length > 0 ? (
        <div className="pill-row">
          <button
            type="button"
            className="pill"
            aria-pressed={sector === null}
            onClick={() => setSector(null)}
          >
            {t("search.allSectors")}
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

      {sectorsError ? <p role="status">{t("search.sectorsUnavailable")}</p> : null}

      {loading ? (
        <>
          <LoadingSkeleton lines={3} label={t("common.loading")} />
          <p role="status">{t("search.loading")}</p>
        </>
      ) : null}

      {error !== null && !loading ? (
        error.isRateLimited ? (
          <RateLimitedState
            key={`${error.requestId}-${error.retryAfterSeconds ?? "none"}`}
            message={error.displayMessage((key: string) => t(key), i18n.language)}
            error={error}
            waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
            retryLabel={t("common.retry")}
            retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
            onRetry={handleRetry}
          />
        ) : (
          <ErrorState
            message={error.displayMessage((key: string) => t(key), i18n.language)}
            requestId={error.requestId}
            retryLabel={t("common.retry")}
            onRetry={handleRetry}
            error={error}
            waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
            retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
          />
        )
      ) : null}

      {!loading && error === null && searched && noticeText !== null ? (
        <p role="status" aria-live="polite" className="search-notice">
          {noticeText}
        </p>
      ) : null}

      {!loading && error === null && searched && results !== null ? (
        results.length === 0 && formulaMatches.length === 0 ? (
          <div className="stack">
            <EmptyState
              message={
                searchNotice?.state === "degraded_no_match"
                  ? t("search.degradedNoMatch")
                  : t("search.empty")
              }
              actionLabel={t("search.clear")}
              onAction={handleClear}
            />
            <p className="muted">{t("search.suggestions")}</p>
          </div>
        ) : (
          <div className="stack">
            <section aria-label={t("search.companiesGroup")} className="stack">
              <h2>{t("search.companiesGroup")}</h2>
              <p role="status" className="muted small">
                {t("search.resultsCount", { count: results.length })}
              </p>
              {results.length === 0 ? (
                <p role="status" className="muted">
                  {searchNotice?.state === "degraded_no_match"
                    ? t("search.degradedNoMatch")
                    : t("search.empty")}
                </p>
              ) : (
                <ul className="card-grid">
                  {results.map((result) => (
                    <li key={result.ticker}>
                      <button
                        type="button"
                        className="clay-card clay-card-interactive stack"
                        onClick={() => onSelectCompany(result.ticker)}
                      >
                        <span className="number stat-card-value">{result.ticker}</span>
                        <span>{result.name}</span>
                        <span className="badge badge-indigo">{result.sector}</span>
                        <span className="muted small">{t("search.figuresNotAvailable")}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            {formulaMatches.length > 0 ? (
              <section aria-label={t("search.formulasGroup")} className="panel stack">
                <h2>{t("search.formulasGroup")}</h2>
                <ul className="stack">
                  {formulaMatches.map((item) => (
                    <li key={item.id}>
                      <strong>{item.name}</strong>
                      <p className="muted">{item.measures}</p>
                      <p className="small">
                        <code>{item.formula}</code>
                      </p>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
            <NotAvailableCard
              heading={t("search.lessonsGroup")}
              note={t("search.lessonsNotAvailable")}
            />
            <NotAvailableCard
              heading={t("search.filingsGroup")}
              note={t("search.filingsNotAvailable")}
            />
          </div>
        )
      ) : null}
    </section>
  );
}
