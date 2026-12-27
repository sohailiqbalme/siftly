import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { getPeers, getPublicCompanyTrace, listCompanies } from "../../api/client";
import type { PeerMetric } from "../../api/types";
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

const MAX_CANDIDATES = 5;
const MAX_ITEMS = 5;

/**
 * FE-06 scrollable data strip (never an automatic marquee):
 * Identifies the measure first, exposes comparable values with documented
 * source and period consistency with the landing trace model, and degrades
 * to a compact coverage notice when no public verified report is available.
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
    const controller = new AbortController();
    void (async () => {
      try {
        const companies = await listCompanies();
        const items: StripItem[] = [];
        for (const candidate of companies.slice(0, MAX_CANDIDATES)) {
          if (!active || controller.signal.aborted) return;
          if (items.length >= MAX_ITEMS) break;
          try {
            const trace = await getPublicCompanyTrace(candidate.ticker, controller.signal);
            const verified = (trace?.metrics ?? []).filter(
              (m) =>
                m.status === "computed" &&
                m.value !== null &&
                Number.isFinite(m.value) &&
                m.periodEnd !== "" &&
                m.evidence.source.trim() !== "" &&
                m.evidence.formula.trim() !== "",
            );
            const preferredFromTrace =
              verified.find((m) => m.metricId === "MET-001") ?? verified[0] ?? null;
            if (preferredFromTrace && preferredFromTrace.value !== null) {
              items.push({
                ticker: candidate.ticker,
                companyName: candidate.name,
                metricId: preferredFromTrace.metricId,
                metricLabel: preferredFromTrace.name,
                unit: preferredFromTrace.unit,
                value: preferredFromTrace.value,
                periodEnd: preferredFromTrace.periodEnd,
                source: preferredFromTrace.evidence.source,
              });
              continue;
            }
            const peers = await getPeers(candidate.ticker);
            const hasPeerProvenance = (m: PeerMetric): boolean =>
              m.companyValue !== null &&
              typeof m.source === "string" &&
              m.source.trim() !== "" &&
              typeof m.periodEnd === "string" &&
              m.periodEnd.trim() !== "";
            const preferredPeer =
              peers.find((m) => m.metric === "MET-001" && hasPeerProvenance(m)) ??
              peers.find(hasPeerProvenance);
            if (
              preferredPeer &&
              preferredPeer.companyValue !== null &&
              preferredPeer.periodEnd &&
              preferredPeer.source
            ) {
              items.push({
                ticker: candidate.ticker,
                companyName: candidate.name,
                metricId: preferredPeer.metric,
                metricLabel: preferredPeer.label,
                unit: preferredPeer.unit ?? "",
                value: preferredPeer.companyValue,
                periodEnd: preferredPeer.periodEnd,
                source: preferredPeer.source,
              });
            }
          } catch {
            continue;
          }
        }
        if (!active || controller.signal.aborted) return;
        setState(items.length > 0 ? { kind: "ready", items } : { kind: "unavailable" });
      } catch {
        if (active && !controller.signal.aborted) setState({ kind: "unavailable" });
      }
    })();
    return () => {
      active = false;
      controller.abort();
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
          <span className="strip-note">{t("tape.notAvailableWeb")}</span>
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
            {leadItem?.source ? <span className="strip-end">{leadItem.source}</span> : null}
          </>
        )}
      </div>
    </div>
  );
}
