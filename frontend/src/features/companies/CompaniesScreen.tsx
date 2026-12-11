import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, listCompanies } from "../../api/client";
import type { CompanyListItem } from "../../api/types";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/** Companies list: real candidate companies from the backend, grouped
 * by sector. Prices are not shown — no licensed price provider yet. */
export function CompaniesScreen({
  onSelectCompany,
}: {
  onSelectCompany: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [companies, setCompanies] = useState<CompanyListItem[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);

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

  const bySector = useMemo(() => {
    const groups = new Map<string, CompanyListItem[]>();
    for (const company of companies ?? []) {
      const group = groups.get(company.sector) ?? [];
      group.push(company);
      groups.set(company.sector, group);
    }
    return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [companies]);

  return (
    <section className="screen stack" aria-label={t("companies.heading")}>
      <div>
        <h2 className="screen-heading">{t("companies.heading")}</h2>
        <p className="muted">{t("companies.subheading")}</p>
        <p className="muted small">{t("tape.priceNotAvailable")}</p>
      </div>
      {error ? (
        <ErrorState
          message={`${t("companies.error")} ${error.displayMessage((key: string) => t(key), i18n.language)}`}
          requestId={error.requestId !== "-" ? error.requestId : undefined}
          retryLabel={t("common.retry")}
          onRetry={() => {
            setError(null);
            setCompanies(null);
            setAttempt((count) => count + 1);
          }}
        />
      ) : companies === null ? (
        <LoadingSkeleton lines={4} label={t("companies.loading")} />
      ) : companies.length === 0 ? (
        <p role="status" className="panel">
          {t("companies.empty")}
        </p>
      ) : (
        bySector.map(([sector, items]) => (
          <div key={sector} className="panel stack">
            <h3>{sector}</h3>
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
