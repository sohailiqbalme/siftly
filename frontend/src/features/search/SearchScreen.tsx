import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  fetchCandidates,
  ingestCompany,
  searchCompanies,
  type CandidateListResponse,
  type Company,
  type IngestionResponse,
} from "../../api/apiClient";

export function SearchScreen({ onSelect }: { onSelect: (company: Company) => void }) {
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [companies, setCompanies] = useState<Company[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [requestId, setRequestId] = useState("");
  const resultsHeadingRef = useRef<HTMLHeadingElement>(null);

  const [ticker, setTicker] = useState("");
  const [ingestLoading, setIngestLoading] = useState(false);
  const [ingestError, setIngestError] = useState("");
  const [ingestRequestId, setIngestRequestId] = useState("");
  const [ingestResult, setIngestResult] = useState<IngestionResponse | null>(null);
  const tickerInputRef = useRef<HTMLInputElement>(null);

  const [candidates, setCandidates] = useState<CandidateListResponse | null>(null);
  const [candidatesError, setCandidatesError] = useState(false);

  // The candidate list is configuration, not search results: load it once
  // so the user can pick a company to ingest without knowing its ticker.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await fetchCandidates();
        if (active) {
          setCandidates(loaded);
        }
      } catch {
        if (active) {
          setCandidatesError(true);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  // Announce the result count and move focus to the results heading when
  // results arrive, so the new content is not silent.
  useEffect(() => {
    if (companies !== null && companies.length > 0) {
      resultsHeadingRef.current?.focus();
    }
  }, [companies]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = query.trim();
    if (trimmed === "") {
      return;
    }
    setLoading(true);
    setErrorMessage("");
    setRequestId("");
    void (async () => {
      try {
        setCompanies(await searchCompanies(trimmed));
      } catch (err) {
        setCompanies(null);
        if (err instanceof ApiError) {
          setErrorMessage(err.localizedMessage(i18n.language));
          setRequestId(err.requestId !== "-" ? err.requestId : "");
        } else {
          setErrorMessage(t("auth.genericError"));
        }
      } finally {
        setLoading(false);
      }
    })();
  };

  const handleIngestSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = ticker.trim().toUpperCase();
    if (trimmed === "") {
      return;
    }
    setIngestLoading(true);
    setIngestError("");
    setIngestRequestId("");
    setIngestResult(null);
    void (async () => {
      try {
        setIngestResult(await ingestCompany(trimmed));
      } catch (err) {
        if (err instanceof ApiError) {
          setIngestError(err.localizedMessage(i18n.language));
          setIngestRequestId(err.requestId !== "-" ? err.requestId : "");
        } else {
          setIngestError(t("auth.genericError"));
        }
      } finally {
        setIngestLoading(false);
      }
    })();
  };

  const fillTicker = (candidateTicker: string) => {
    setTicker(candidateTicker);
    tickerInputRef.current?.focus();
  };

  const prototypeTickers = candidates?.prototype_test_set ?? [];
  const candidateSectors = candidates?.sectors ?? {};

  return (
    <section aria-label={t("search.heading")}>
      <h2>
        <Icon name="search" /> {t("search.heading")}
      </h2>
      <form onSubmit={handleSubmit}>
        <label htmlFor="search-query">{t("search.label")}</label>
        <input
          id="search-query"
          type="search"
          value={query}
          placeholder={t("search.placeholder")}
          onChange={(event) => setQuery(event.target.value)}
        />
        <button type="submit" disabled={loading || query.trim() === ""}>
          {t("search.button")}
        </button>
      </form>
      {loading ? <p role="status">{t("search.loading")}</p> : null}
      {errorMessage ? (
        <>
          <p role="alert">{errorMessage}</p>
          {requestId ? (
            <p>
              <small>{t("auth.requestId", { id: requestId })}</small>
            </p>
          ) : null}
        </>
      ) : null}
      {companies !== null && !loading && !errorMessage ? (
        companies.length === 0 ? (
          <p role="status">{t("search.noResults")}</p>
        ) : (
          <>
            <p role="status">{t("search.resultsCount", { count: companies.length })}</p>
            <h3 ref={resultsHeadingRef} tabIndex={-1}>
              {t("search.resultsHeading")}
            </h3>
            <ul>
              {companies.map((company) => (
                <li key={company.company_id}>
                  <p>
                    {company.name} — {company.sector} ({company.market_code})
                  </p>
                  <button
                    type="button"
                    aria-label={`${t("search.select")}: ${company.name}`}
                    onClick={() => onSelect(company)}
                  >
                    {t("search.select")}
                  </button>
                </li>
              ))}
            </ul>
          </>
        )
      ) : null}

      <h3>{t("search.ingestHeading")}</h3>
      <form onSubmit={handleIngestSubmit}>
        <label htmlFor="ingest-ticker">{t("search.ingestLabel")}</label>
        <input
          id="ingest-ticker"
          ref={tickerInputRef}
          type="text"
          value={ticker}
          placeholder={t("search.ingestPlaceholder")}
          onChange={(event) => setTicker(event.target.value)}
        />
        <button type="submit" disabled={ingestLoading || ticker.trim() === ""}>
          {t("search.ingestButton")}
        </button>
      </form>
      {ingestLoading ? <p role="status">{t("search.ingestLoading")}</p> : null}
      {ingestError ? (
        <>
          <p role="alert">{ingestError}</p>
          {ingestRequestId ? (
            <p>
              <small>{t("auth.requestId", { id: ingestRequestId })}</small>
            </p>
          ) : null}
        </>
      ) : null}
      {ingestResult && !ingestLoading && !ingestError ? (
        <>
          <p role="status">
            {t("search.ingestSuccess", {
              name: ingestResult.company.name,
              statements: ingestResult.statements_ingested,
              prices: ingestResult.price_bars_ingested,
            })}
          </p>
          <button type="button" onClick={() => onSelect(ingestResult.company)}>
            {t("search.select")}
          </button>
        </>
      ) : null}

      <h3>{t("search.candidatesHeading")}</h3>
      {candidates === null && !candidatesError ? (
        <p role="status">{t("search.candidatesLoading")}</p>
      ) : null}
      {candidatesError ? <p>{t("search.candidatesError")}</p> : null}
      {candidates !== null ? (
        prototypeTickers.length === 0 && Object.keys(candidateSectors).length === 0 ? (
          <p>{t("search.candidatesEmpty")}</p>
        ) : (
          <>
            {prototypeTickers.length > 0 ? (
              <>
                <h4>{t("search.candidatesPrototype")}</h4>
                <ul>
                  {prototypeTickers.map((candidateTicker) => (
                    <li key={candidateTicker}>
                      <button type="button" onClick={() => fillTicker(candidateTicker)}>
                        {candidateTicker}
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
            {Object.entries(candidateSectors).map(([sector, tickers]) => (
              <div key={sector}>
                <h4>{sector}</h4>
                <ul>
                  {tickers.map((candidateTicker) => (
                    <li key={candidateTicker}>
                      <button type="button" onClick={() => fillTicker(candidateTicker)}>
                        {candidateTicker}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </>
        )
      ) : null}
    </section>
  );
}
