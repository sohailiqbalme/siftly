import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getPeers, listCompanies } from "../../api/client";
import type { CompanyListItem, PeerMetric } from "../../api/types";
import { Icon } from "../../components/Icon";
import { NumberLine } from "../../components/NumberLine";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { formatIsoDate } from "@siftly/shared";
import { formatMetricValue } from "../../components/metricGuide";
import { MetricGuide } from "../../components/FigureGuide";

/**
 * Peers screen (brief section 3): where each company sits against its
 * peers — median and range only, never a ranking. Five number lines in a
 * fixed order; a metric missing from the backend comparison still renders
 * its line as "Not available" (fail closed, never skipped silently).
 * Every number comes from the real backend via listCompanies()/getPeers().
 */
export function PeersScreen({
  watchlist,
  onToggleWatchlist,
  onAskQuestion,
  onSelectCompany,
}: {
  watchlist: string[];
  onToggleWatchlist: (ticker: string) => void;
  onAskQuestion: (question: string) => void;
  onSelectCompany: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [companies, setCompanies] = useState<CompanyListItem[] | null>(null);
  const [companiesLoading, setCompaniesLoading] = useState(true);
  const [companiesError, setCompaniesError] = useState<PeerErrorState | null>(null);
  const [peers, setPeers] = useState<PeerMetric[] | null>(null);
  const [peersLoading, setPeersLoading] = useState(true);
  const [peersError, setPeersError] = useState<PeerErrorState | null>(null);
  const [selectedSector, setSelectedSector] = useState<string | null>(null);
  const [viewedTicker, setViewedTicker] = useState<string | null>(null);
  const [watchlistOnly, setWatchlistOnly] = useState(false);
  const [question, setQuestion] = useState("");
  // Company rows sort alphabetically by ticker until the user picks a
  // column; there is never a rank column (standing rule).
  const [sortKey, setSortKey] = useState<"ticker" | "name" | "sector">("ticker");
  const [sortAsc, setSortAsc] = useState(true);
  const [reloadNonce, setReloadNonce] = useState(0);
  const notifiedTicker = useRef<string | null>(null);
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await listCompanies();
        if (active) setCompanies(loaded);
      } catch (err) {
        if (active) setCompaniesError(toErrorState(err, (key) => t(key), i18n.language));
      } finally {
        if (active) setCompaniesLoading(false);
      }
    })();
    return () => {
      active = false;
    };
    // t and i18n.language are stable for the load; reloadNonce re-runs it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadNonce]);

  const sectors = Array.from(new Set((companies ?? []).map((company) => company.sector)));
  const visibleCompanies = (companies ?? []).filter(
    (company) =>
      (selectedSector === null || company.sector === selectedSector) &&
      (!watchlistOnly || watchlist.includes(company.ticker)),
  );
  const effectiveTicker =
    viewedTicker !== null && visibleCompanies.some((company) => company.ticker === viewedTicker)
      ? viewedTicker
      : (visibleCompanies[0]?.ticker ?? null);
  const viewedCompany =
    effectiveTicker === null
      ? null
      : ((companies ?? []).find((company) => company.ticker === effectiveTicker) ?? null);

  useEffect(() => {
    if (effectiveTicker !== null && notifiedTicker.current !== effectiveTicker) {
      notifiedTicker.current = effectiveTicker;
      onSelectCompany(effectiveTicker);
    }
  }, [effectiveTicker, onSelectCompany]);

  // The peer state resets when the viewed company changes, in an
  // effect — never setState during render. The reset is synchronous
  // state for the incoming load, not an external subscription, so the
  // effect-setState rule is disabled for these lines.
  useEffect(() => {
    /* eslint-disable react-hooks/set-state-in-effect */
    setPeers(null);
    setPeersError(null);
    if (effectiveTicker !== null) {
      setPeersLoading(true);
    } else if (companies !== null) {
      // The company list loaded but holds no company to view: the
      // skeleton goes down instead of flashing five "Not available"
      // lines first.
      setPeersLoading(false);
    }
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [effectiveTicker, companies]);

  useEffect(() => {
    if (effectiveTicker === null) {
      return;
    }
    let active = true;
    void (async () => {
      try {
        const loaded = await getPeers(effectiveTicker);
        if (active) setPeers(loaded);
      } catch (err) {
        if (active) {
          setPeers(null);
          setPeersError(toErrorState(err, (key) => t(key), i18n.language));
        }
      } finally {
        if (active) setPeersLoading(false);
      }
    })();
    return () => {
      active = false;
    };
    // t and i18n.language are stable for the load; reloadNonce re-runs it.
    // companies is a dep so the first load starts once the list arrives.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveTicker, reloadNonce, companies]);

  const handleRetry = () => {
    setCompaniesLoading(true);
    setCompaniesError(null);
    setPeersLoading(true);
    setPeersError(null);
    setReloadNonce((nonce) => nonce + 1);
  };

  const handleAsk = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = question.trim();
    if (trimmed === "") return;
    onAskQuestion(trimmed);
  };

  const inWatchlist = effectiveTicker !== null && watchlist.includes(effectiveTicker);
  const sortedCompanies = [...visibleCompanies].sort((a, b) => {
    const compared = a[sortKey].localeCompare(b[sortKey]);
    return sortAsc ? compared : -compared;
  });
  const toggleSort = (key: "ticker" | "name" | "sector") => {
    if (key === sortKey) {
      setSortAsc((asc) => !asc);
    } else {
      setSortKey(key);
      setSortAsc(true);
    }
  };

  return (
    <section className="screen" aria-label={t("peers.heading")}>
      <div className="page-head">
        <h1 className="screen-heading">
          <Icon name="chart" /> {t("peers.heading")}
        </h1>
        <p className="muted">{t("peers.subheading")}</p>
      </div>
      {companiesLoading ? (
        <LoadingSkeleton lines={5} label={t("common.loading")} />
      ) : companiesError !== null ? (
        <ErrorState
          message={companiesError.message}
          requestId={companiesError.requestId}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
          error={companiesError.error}
          waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
          retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
        />
      ) : (
        <div className="stack">
          <details open className="glass-panel filter-rail stack">
            <summary className="filter-rail-summary">{t("workspace.filterRailToggle")}</summary>
            <div className="stack" style={{ marginTop: 12 }}>
              <div className="pill-row">
                <button
                  type="button"
                  className="pill"
                  aria-pressed={selectedSector === null}
                  onClick={() => setSelectedSector(null)}
                >
                  {t("peers.allSectors")}
                </button>
                {sectors.map((sector) => (
                  <button
                    key={sector}
                    type="button"
                    className="pill"
                    aria-pressed={selectedSector === sector}
                    onClick={() => setSelectedSector(sector)}
                  >
                    {sector}
                  </button>
                ))}
              </div>
              {selectedSector !== null || watchlistOnly ? (
                <div className="row" role="status">
                  {selectedSector !== null ? (
                    <button
                      type="button"
                      className="evidence-chip"
                      onClick={() => setSelectedSector(null)}
                    >
                      {selectedSector} ×
                    </button>
                  ) : null}
                  {watchlistOnly ? (
                    <button
                      type="button"
                      className="evidence-chip"
                      onClick={() => setWatchlistOnly(false)}
                    >
                      {t("peers.watchlistOnly")} ×
                    </button>
                  ) : null}
                </div>
              ) : null}
              <div className="row row-align-end">
                <div className="field">
                  <label htmlFor="peers-company">{t("peers.chooseCompany")}</label>
                  <select
                    id="peers-company"
                    value={effectiveTicker ?? ""}
                    disabled={visibleCompanies.length === 0}
                    onChange={(event) => setViewedTicker(event.target.value)}
                  >
                    {visibleCompanies.map((company) => (
                      <option key={company.ticker} value={company.ticker}>
                        {company.name}
                      </option>
                    ))}
                  </select>
                </div>
                {effectiveTicker !== null ? (
                  <button
                    type="button"
                    className="pill"
                    onClick={() => onToggleWatchlist(effectiveTicker)}
                  >
                    {inWatchlist ? t("peers.removeFromWatchlist") : t("peers.addToWatchlist")}
                  </button>
                ) : null}
                <label className="row">
                  <input
                    type="checkbox"
                    checked={watchlistOnly}
                    onChange={(event) => setWatchlistOnly(event.target.checked)}
                  />
                  {t("peers.watchlistOnly")}
                </label>
              </div>
              <form onSubmit={handleAsk} className="row row-align-end">
                <div className="field">
                  <label htmlFor="peers-question">{t("peers.questionLabel")}</label>
                  <input
                    id="peers-question"
                    type="text"
                    value={question}
                    placeholder={t("peers.questionPlaceholder")}
                    maxLength={1000}
                    onChange={(event) => setQuestion(event.target.value)}
                  />
                </div>
                <button type="submit" className="btn-accent" disabled={question.trim() === ""}>
                  {t("peers.askButton")}
                </button>
              </form>
            </div>
          </details>
          <section className="panel stack" aria-label={t("peers.companiesHeading")}>
            <h2>{t("peers.companiesHeading")}</h2>
            <div
              className="table-scroll"
              tabIndex={0}
              role="region"
              aria-label={t("peers.companiesHeading")}
            >
              <table className="data-table">
                <thead>
                  <tr>
                    {(
                      [
                        ["ticker", t("peers.tickerColumn")],
                        ["name", t("peers.nameColumn")],
                        ["sector", t("peers.sectorColumn")],
                      ] as const
                    ).map(([key, label]) => (
                      <th
                        key={key}
                        scope="col"
                        aria-sort={
                          sortKey === key ? (sortAsc ? "ascending" : "descending") : undefined
                        }
                      >
                        <button
                          type="button"
                          className="sort-btn"
                          aria-label={t("peers.sortBy", { column: label })}
                          onClick={() => toggleSort(key)}
                        >
                          {label}
                          {sortKey === key ? (sortAsc ? " \u2191" : " \u2193") : ""}
                        </button>
                      </th>
                    ))}
                    <th scope="col">{t("peers.priceColumn")}</th>
                    <th scope="col">{t("peers.watchlistColumn")}</th>
                  </tr>
                </thead>
                <tbody>
                  {sortedCompanies.map((company) => {
                    const watched = watchlist.includes(company.ticker);
                    return (
                      <tr key={company.ticker}>
                        <td>
                          <button
                            type="button"
                            aria-label={t("peers.openCompany", { ticker: company.ticker })}
                            onClick={() => setViewedTicker(company.ticker)}
                          >
                            {company.ticker}
                          </button>
                        </td>
                        <td>
                          {company.name && company.name !== company.ticker ? company.name : "—"}
                        </td>
                        <td>{company.sector}</td>
                        <td className="muted">{t("analysis.notAvailable")}</td>
                        <td>
                          <button
                            type="button"
                            className="icon-btn star-btn"
                            aria-pressed={watched}
                            aria-label={t(watched ? "peers.starRemove" : "peers.starAdd", {
                              ticker: company.ticker,
                            })}
                            onClick={() => onToggleWatchlist(company.ticker)}
                          >
                            <Icon name="star" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="muted small">{t("peers.priceNote")}</p>
          </section>
          {peersLoading ? (
            <LoadingSkeleton lines={5} label={t("common.loading")} />
          ) : peersError !== null ? (
            <ErrorState
              message={peersError.message}
              requestId={peersError.requestId}
              retryLabel={t("common.retry")}
              onRetry={handleRetry}
              error={peersError.error}
              waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
              retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
            />
          ) : effectiveTicker === null ? (
            (companies ?? []).length === 0 ? (
              <EmptyState
                message={t("peers.empty")}
                actionLabel={t("common.retry")}
                onAction={handleRetry}
              />
            ) : (
              <EmptyState
                message={t("peers.emptyFiltered")}
                actionLabel={t("peers.clearFilters")}
                onAction={() => {
                  setSelectedSector(null);
                  setWatchlistOnly(false);
                }}
              />
            )
          ) : (
            <div className="stack">
              {METRIC_ROWS.map((row) => {
                const found = peers?.find((metric) => metric.metric === row.metric);
                return (
                  <NumberLine
                    key={row.metric}
                    label={t(`figures.metrics.${row.slug}.name`)}
                    companyTicker={effectiveTicker}
                    companyName={viewedCompany?.name ?? effectiveTicker}
                    companyValue={found?.companyValue ?? null}
                    peers={found?.peers ?? []}
                    median={found?.median ?? null}
                    min={found?.min ?? null}
                    max={found?.max ?? null}
                    trail={found?.trail ?? [null, null, null, null, null]}
                    source={found?.source ?? ""}
                    filedDate={null}
                    formatValue={(value) =>
                      formatMetricValue(row.metric, value, found?.unit ?? "", {
                        language: i18n.language,
                        scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                      })
                    }
                    meaning={t(`figures.metrics.${row.slug}.meaning`)}
                    read={t(`figures.metrics.${row.slug}.read`)}
                    periodLabel={
                      found?.periodEnd
                        ? t("figures.periodEnded", {
                            date: formatIsoDate(found.periodEnd, i18n.language),
                          })
                        : undefined
                    }
                  />
                );
              })}
              <section className="panel stack" aria-label={t("peers.summaryHeading")}>
                <h2>{t("peers.summaryHeading")}</h2>
                <div
                  className="table-scroll"
                  tabIndex={0}
                  role="region"
                  aria-label={t("peers.summaryHeading")}
                >
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th scope="col">{t("company.metricColumn")}</th>
                        <th scope="col" className="number">
                          {t("analysis.peerMedian")}
                        </th>
                        <th scope="col" className="number">
                          {t("analysis.peerMin")}
                        </th>
                        <th scope="col" className="number">
                          {t("analysis.peerMax")}
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {METRIC_ROWS.map((row) => {
                        const found = peers?.find((metric) => metric.metric === row.metric);
                        const cell = (value: number | null | undefined) =>
                          value === null || value === undefined
                            ? t("analysis.notAvailable")
                            : formatMetricValue(row.metric, value, found?.unit ?? "", {
                                language: i18n.language,
                                scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                              });
                        return (
                          <tr key={row.metric}>
                            <th scope="row">
                              {t(`figures.metrics.${row.slug}.name`)}
                              <MetricGuide metricId={row.metric} />
                              {found?.periodEnd ? (
                                <p className="small muted">
                                  {t("figures.periodEnded", {
                                    date: formatIsoDate(found.periodEnd, i18n.language),
                                  })}
                                </p>
                              ) : null}
                            </th>
                            <td className="number">
                              <bdi>{cell(found?.median)}</bdi>
                            </td>
                            <td className="number">
                              <bdi>{cell(found?.min)}</bdi>
                            </td>
                            <td className="number">
                              <bdi>{cell(found?.max)}</bdi>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

/** The five number lines, in the fixed order the screen always renders. */
const METRIC_ROWS = [
  { metric: "MET-025", slug: "altmanScore" },
  { metric: "MET-008", slug: "returnOnInvestedCapital" },
  { metric: "MET-020", slug: "priceToEarnings" },
  { metric: "MET-001", slug: "revenueGrowth" },
  { metric: "MET-011", slug: "debtToEquity" },
] as const;

interface PeerErrorState {
  message: string;
  requestId: string;
  /** Kept so a 429 can show its wait and hold Retry back. */
  error: ApiError | null;
}

function toErrorState(
  err: unknown,
  translate: (key: string) => string,
  language: string,
): PeerErrorState {
  if (err instanceof ApiError) {
    return {
      message: err.displayMessage(translate, language),
      requestId: err.requestId !== "-" ? err.requestId : "",
      error: err,
    };
  }
  return { message: translate("apiErrors.network_error"), requestId: "", error: null };
}
