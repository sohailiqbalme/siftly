import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getPeers, listCompanies } from "../../api/client";
import type { CompanyListItem, PeerMetric } from "../../api/types";
import { Icon } from "../../components/Icon";
import { NumberLine } from "../../components/NumberLine";
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  OfflineBanner,
} from "../../components/ScreenStates";
import { formatNumber } from "../../components/formatNumber";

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
  const [companiesError, setCompaniesError] = useState<{
    message: string;
    requestId: string;
  } | null>(null);
  const [peers, setPeers] = useState<PeerMetric[] | null>(null);
  const [peersLoading, setPeersLoading] = useState(true);
  const [peersError, setPeersError] = useState<{ message: string; requestId: string } | null>(null);
  const [selectedSector, setSelectedSector] = useState<string | null>(null);
  const [viewedTicker, setViewedTicker] = useState<string | null>(null);
  const [watchlistOnly, setWatchlistOnly] = useState(false);
  const [question, setQuestion] = useState("");
  const [reloadNonce, setReloadNonce] = useState(0);
  const [online, setOnline] = useState(() => navigator.onLine);
  const notifiedTicker = useRef<string | null>(null);

  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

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

  // Adjust the peer state while rendering when the viewed company changes:
  // the load effect below only fetches, it never resets state itself.
  const [prevTicker, setPrevTicker] = useState<string | null>(null);
  if (prevTicker !== effectiveTicker) {
    setPrevTicker(effectiveTicker);
    setPeers(null);
    setPeersError(null);
    setPeersLoading(effectiveTicker !== null);
  } else if (effectiveTicker === null && companies !== null && peersLoading) {
    // The company list loaded but holds no company to view: the skeleton
    // goes down instead of flashing five "Not available" lines first.
    setPeersLoading(false);
  }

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

  return (
    <section className="screen" aria-label={t("peers.heading")}>
      <h2>
        <Icon name="chart" /> {t("peers.heading")}
      </h2>
      {online ? null : <OfflineBanner message={t("common.offline")} />}
      {companiesLoading ? (
        <LoadingSkeleton lines={5} />
      ) : companiesError !== null ? (
        <ErrorState
          message={companiesError.message}
          requestId={companiesError.requestId}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
        />
      ) : (
        <div className="stack">
          <div className="glass-panel stack">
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
            <div className="row">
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
              <label className="field">
                <input
                  type="checkbox"
                  checked={watchlistOnly}
                  onChange={(event) => setWatchlistOnly(event.target.checked)}
                />
                {t("peers.watchlistOnly")}
              </label>
            </div>
            <form onSubmit={handleAsk} className="row">
              <div className="field">
                <label htmlFor="peers-question">{t("peers.questionLabel")}</label>
                <input
                  id="peers-question"
                  type="text"
                  value={question}
                  placeholder={t("peers.questionPlaceholder")}
                  onChange={(event) => setQuestion(event.target.value)}
                />
              </div>
              <button type="submit" className="btn-accent" disabled={question.trim() === ""}>
                {t("peers.askButton")}
              </button>
            </form>
          </div>
          {peersLoading ? (
            <LoadingSkeleton lines={5} />
          ) : peersError !== null ? (
            <ErrorState
              message={peersError.message}
              requestId={peersError.requestId}
              retryLabel={t("common.retry")}
              onRetry={handleRetry}
            />
          ) : effectiveTicker === null ? (
            <EmptyState message={t("peers.noMetrics")} />
          ) : (
            <div className="stack">
              {METRIC_ROWS.map((row) => {
                const found = peers?.find((metric) => metric.metric === row.metric);
                return (
                  <NumberLine
                    key={row.metric}
                    label={t(row.labelKey)}
                    companyTicker={effectiveTicker}
                    companyName={viewedCompany?.name ?? effectiveTicker}
                    companyValue={found?.companyValue ?? null}
                    peers={found?.peers ?? []}
                    median={found?.median ?? null}
                    min={found?.min ?? null}
                    max={found?.max ?? null}
                    trail={found?.trail ?? [null, null, null, null, null]}
                    source="SEC EDGAR"
                    filedDate={null}
                    formatValue={(value) => formatNumber(value)}
                  />
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

/** The five number lines, in the fixed order the screen always renders. */
const METRIC_ROWS = [
  { metric: "MET-025", labelKey: "peers.metricAltman" },
  { metric: "MET-008", labelKey: "peers.metricRoc" },
  { metric: "MET-020", labelKey: "peers.metricPe" },
  { metric: "MET-001", labelKey: "peers.metricRevenueGrowth" },
  { metric: "MET-011", labelKey: "peers.metricDebtEquity" },
] as const;

function toErrorState(
  err: unknown,
  translate: (key: string) => string,
  language: string,
): { message: string; requestId: string } {
  if (err instanceof ApiError) {
    return {
      message: err.displayMessage(translate, language),
      requestId: err.requestId !== "-" ? err.requestId : "",
    };
  }
  return { message: translate("apiErrors.network_error"), requestId: "" };
}
