import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { getPeers, listCompanies } from "../../api/client";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";

interface TapeItem {
  ticker: string;
  metricId: string;
  metricLabel: string;
  unit: string;
  value: number;
}

type TapeState =
  { kind: "loading" } | { kind: "ready"; items: TapeItem[] } | { kind: "unavailable" };

/** Curated flagship tickers checked first so Landing avoids 404 noise on unbuilt tickers. */
const PREFERRED_TICKERS = ["AAPL", "MSFT", "NVDA", "META"];
const MAX_CANDIDATES = 4;
const MAX_ITEMS = 4;

function usePktClock(): string {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Karachi",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(now);
}

/**
 * Ticker tape (brief section 3, standing rule: real figures only).
 * Raw prices are never displayed (free end-of-day provider terms),
 * so the tape never shows a price or a move. It shows real reported figures from the backend —
 * ticker, metric name, value, source named (SEC EDGAR filings) — using
 * the same public candidates + peers reads the cover uses. When no
 * reported figure can be loaded it fails closed with a truthful
 * Not-available strip, a Retry, and the PKT clock.
 */
export function TickerTape() {
  const { t, i18n } = useTranslation();
  const clock = usePktClock();
  const [state, setState] = useState<TapeState>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const companies = await listCompanies();
        const ordered = [
          ...PREFERRED_TICKERS.map((tkr) => companies.find((c) => c.ticker === tkr)).filter(
            (c): c is NonNullable<typeof c> => Boolean(c),
          ),
          ...companies.filter((c) => !PREFERRED_TICKERS.includes(c.ticker)),
        ];
        const items: TapeItem[] = [];
        for (const candidate of ordered.slice(0, MAX_CANDIDATES)) {
          if (items.length >= MAX_ITEMS) break;
          try {
            const metrics = await getPeers(candidate.ticker);
            const valued = metrics.find((metric) => metric.companyValue !== null);
            if (valued && valued.companyValue !== null) {
              items.push({
                ticker: candidate.ticker,
                metricId: valued.metric,
                metricLabel: valued.label,
                unit: valued.unit ?? "",
                value: valued.companyValue,
              });
            }
          } catch {
            // This candidate has no readable report: try the next one.
            continue;
          }
        }
        if (!active) return;
        setState(items.length > 0 ? { kind: "ready", items } : { kind: "unavailable" });
      } catch {
        if (active) setState({ kind: "unavailable" });
      }
    })();
    return () => {
      active = false;
    };
  }, [attempt]);

  const retry = () => {
    setState({ kind: "loading" });
    setAttempt((count) => count + 1);
  };

  return (
    <div className="ticker-tape" role="region" aria-label={t("tape.label")}>
      <div className="tape-viewport">
        {state.kind === "ready" ? (
          <div
            className="tape-track"
            style={{ animationDuration: `${Math.max(24, state.items.length * 9)}s` }}
          >
            {[...state.items, ...state.items].map((item, index) => (
              <span
                className="tape-item"
                key={`${item.ticker}-${index}`}
                aria-hidden={index >= state.items.length}
              >
                <span className="tape-ticker">{item.ticker}</span>
                <span>
                  <bdi>
                    {metricSlug(item.metricId)
                      ? t(`figures.metrics.${metricSlug(item.metricId)}.name`)
                      : item.metricLabel}{" "}
                    {formatMetricValue(item.metricId, item.value, item.unit, {
                      language: i18n.language,
                      scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                    })}
                  </bdi>
                </span>
                <span className="tape-source">SEC EDGAR</span>
              </span>
            ))}
            <span className="tape-item">
              <span className="tape-source">{t("tape.priceNotAvailable")}</span>
            </span>
          </div>
        ) : state.kind === "loading" ? (
          <span className="tape-note" role="status">
            {t("common.loading")}
          </span>
        ) : (
          <span className="tape-note">
            {t("tape.notAvailable")}{" "}
            <button
              type="button"
              onClick={retry}
              aria-label={t("tape.retry")}
              style={{
                color: "inherit",
                textDecoration: "underline",
                minHeight: 38,
                fontWeight: 700,
              }}
            >
              {t("common.retry")}
            </button>
          </span>
        )}
      </div>
      <span className="tape-clock">
        <span>{t("tape.clockLabel")}</span>
        <span className="tape-time">{clock} PKT</span>
      </span>
    </div>
  );
}
