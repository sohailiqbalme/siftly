import { useTranslation } from "react-i18next";
import type { CompanyDetail, PeerMetric } from "../../api/types";
import { NumberLine } from "../../components/NumberLine";
import { metricSlug } from "../../components/metricGuide";
import { useMetricDisplay } from "./useMetricDisplay";

/** Peers tab: number lines against sector peers — median and range
 * only, no ranking. */
export function CompanyPeersTab({ detail, peers }: { detail: CompanyDetail; peers: PeerMetric[] }) {
  const { t } = useTranslation();
  const { plainMetricName, fmtMetric, periodLabel } = useMetricDisplay();
  return (
    <section>
      <h2>{t("company.numberLinesHeading")}</h2>
      {peers.length === 0 ? (
        <p role="status" className="muted">
          {t("peers.noMetrics")}
        </p>
      ) : (
        <div className="stack">
          {peers.map((metric) => (
            <NumberLine
              key={metric.metric}
              label={plainMetricName(metric.metric, metric.label)}
              companyTicker={detail.ticker}
              companyName={detail.name}
              companyValue={metric.companyValue}
              peers={metric.peers}
              median={metric.median}
              min={metric.min}
              max={metric.max}
              trail={metric.trail}
              source={t("sources.cards.0.name")}
              filedDate={null}
              formatValue={(value) => fmtMetric(metric.metric, value, metric.unit ?? "")}
              meaning={
                metricSlug(metric.metric)
                  ? t(`figures.metrics.${metricSlug(metric.metric)}.meaning`)
                  : null
              }
              read={
                metricSlug(metric.metric)
                  ? t(`figures.metrics.${metricSlug(metric.metric)}.read`)
                  : null
              }
              periodLabel={metric.periodEnd ? periodLabel(metric.periodEnd) : undefined}
            />
          ))}
        </div>
      )}
    </section>
  );
}
