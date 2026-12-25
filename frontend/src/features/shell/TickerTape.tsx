import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { getPeers, listCompanies } from "../../api/client";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { NavSvg } from "./NavSvg";
import type { View } from "./views";

interface StripItem {
  ticker: string;
  companyName: string;
  metricId: string;
  metricLabel: string;
  unit: string;
  value: number;
  periodEnd: string;
  source: string;
}

type StripState =
  { kind: "loading" } | { kind: "ready"; items: StripItem[] } | { kind: "unavailable" };

const PREFERRED_TICKERS = ["AAPL", "MSFT", "NVDA", "META"];
const MAX_CANDIDATES = 5;
const MAX_ITEMS = 5;

/**
 * FE-06 scrollable data strip (never an automatic marquee):
 * Identifies the measure first, exposes comparable values with directional
 * text, source, and period, and degrades to a compact coverage link when
 * no public report is available.
 */
export function TickerTape({
  onSelectCompany,
  onNavigate,
}: {
  onSelectCompany?: (ticker: string) => void;
  onNavigate?: (view: View) => void;
}) {
  const { t, i18n } = useTranslation();
  const [state, setState] = useState<StripState>({ kind: "loading" });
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
        const items: StripItem[] = [];
        for (const candidate of ordered.slice(0, MAX_CANDIDATES)) {
          if (items.length >= MAX_ITEMS) break;
          try {
            const metrics = await getPeers(candidate.ticker);
            const preferred =
              metrics.find((m) => m.metric === "MET-001" && m.companyValue !== null) ??
              metrics.find((m) => m.companyValue !== null);
            if (preferred && preferred.companyValue !== null) {
              items.push({
                ticker: candidate.ticker,
                companyName: candidate.name,
                metricId: preferred.metric,
                metricLabel: preferred.label,
                unit: preferred.unit ?? "",
                value: preferred.companyValue,
                periodEnd: preferred.periodEnd ?? "",
                source: preferred.source || "SEC EDGAR",
              });
            }
          } catch {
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

  if (state.kind === "unavailable") {
    return (
      <div className="data-strip-wrap">
        <div className="data-strip" role="region" aria-label={t("tape.label")}>
          <span className="strip-measure">
            <NavSvg name="activity" size={16} />
            <span>{t("shell.stripCoverage")}</span>
          </span>
          <i aria-hidden="true" />
          <span className="strip-note">{t("tape.notAvailable")}</span>
          <div className="strip-end row">
            {onNavigate ? (
              <button
                type="button"
                className="strip-link-btn"
                onClick={() => onNavigate("sources")}
              >
                {t("footer.sourceCoverage")}
              </button>
            ) : null}
            <button
              type="button"
              className="strip-link-btn"
              aria-label={t("tape.retry")}
              onClick={retry}
            >
              {t("common.retry")}
            </button>
          </div>
        </div>
      </div>
    );
  }

  const leadItem = state.kind === "ready" ? state.items[0] : null;
  const leadSlug = leadItem ? metricSlug(leadItem.metricId) : null;
  const measureName = leadItem
    ? leadSlug
      ? t(`figures.metrics.${leadSlug}.name`)
      : leadItem.metricLabel
    : t("shell.stripMeasure");

  return (
    <div className="data-strip-wrap">
      <div className="data-strip" role="region" aria-label={t("tape.label")}>
        <strong className="strip-measure">
          <NavSvg name="activity" size={16} />
          <span>{measureName}</span>
        </strong>
        <i aria-hidden="true" />
        {state.kind === "loading" ? (
          <span className="strip-note" role="status">
            {t("common.loading")}
          </span>
        ) : (
          <>
            {state.items.map((item) => {
              const formatted = formatMetricValue(item.metricId, item.value, item.unit, {
                language: i18n.language,
                scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
              });
              const isNegative = item.value < 0;
              return (
                <button
                  key={`${item.ticker}-${item.metricId}`}
                  type="button"
                  className="strip-item"
                  onClick={() => {
                    if (onSelectCompany) onSelectCompany(item.ticker);
                    else if (onNavigate) onNavigate("companies");
                  }}
                >
                  <span className="strip-ticker">{item.ticker}</span>
                  <span className={isNegative ? "strip-val-neg" : "strip-val-pos"} data-numeric="">
                    <bdi>{formatted}</bdi>
                  </span>
                  {item.periodEnd ? (
                    <span className="strip-period">
                      {formatIsoDate(item.periodEnd, i18n.language)}
                    </span>
                  ) : null}
                </button>
              );
            })}
            <span className="strip-end">
              {leadItem?.source ? `${leadItem.source}` : t("shell.stripSnapshot")}
            </span>
          </>
        )}
      </div>
    </div>
  );
}
