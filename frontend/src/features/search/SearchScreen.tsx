import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { ApiError, searchCompanies, type Company } from "../../api/apiClient";

export function SearchScreen({ onSelect }: { onSelect: (company: Company) => void }) {
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [companies, setCompanies] = useState<Company[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [requestId, setRequestId] = useState("");
  const resultsHeadingRef = useRef<HTMLHeadingElement>(null);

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
    </section>
  );
}
