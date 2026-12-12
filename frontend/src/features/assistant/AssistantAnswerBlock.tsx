import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import type { AssistantAnswerWithFlag } from "../../api/client";
import type { PeerMetric } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { MetricGuide } from "../../components/FigureGuide";
import { Icon } from "../../components/Icon";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { plainDisplayText } from "../../components/plainText";

type VerifiedMetric = PeerMetric & { companyValue: number };

function isVerifiedMetric(metric: PeerMetric): metric is VerifiedMetric {
  return metric.companyValue !== null;
}

/** The answer to one question: text, evidence chips for its figures, the
 * verifier badge, and — when the verifier failed or the reply is the
 * fixed advice reply — the company's verified figures from getPeers.
 * The advice reply carries the explicit isAdvice flag and never shows
 * the verifier badge: it verified no figures. */
export function AssistantAnswerBlock({
  answer,
  peers,
}: {
  answer: AssistantAnswerWithFlag;
  peers: PeerMetric[] | null;
}) {
  const { t, i18n } = useTranslation();
  const showVerified = answer.isAdvice || !answer.verifierPassed;
  const verified = (peers ?? []).filter(isVerifiedMetric);
  return (
    <div className="stack">
      <p>{plainDisplayText(answer.text)}</p>
      {answer.figures.length > 0 ? (
        <details>
          <summary>{t("assistant.citationsHeading")}</summary>
          <div className="row">
            {answer.figures.map((figure, index) => (
              <EvidenceChip
                key={`${figure.source}-${index}`}
                source={figure.source}
                filedDate={figure.filedDate}
              />
            ))}
          </div>
        </details>
      ) : null}
      {answer.isAdvice ? null : (
        <p>
          <span className="verifier-badge">
            <Icon name="check" size={14} />
            {answer.verifierPassed ? t("company.verifierPassed") : t("company.verifierFailed")}
          </span>
        </p>
      )}
      {showVerified && verified.length > 0 ? (
        <div className="stack">
          {verified.map((metric) => (
            <div key={metric.metric} className="stack">
              <p>
                <span>
                  {metricSlug(metric.metric)
                    ? t(`figures.metrics.${metricSlug(metric.metric)}.name`)
                    : plainDisplayText(metric.label)}
                  :{" "}
                </span>
                <span className="number">
                  <bdi>
                    {formatMetricValue(metric.metric, metric.companyValue, metric.unit ?? "", {
                      language: i18n.language,
                      scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                    })}
                  </bdi>
                </span>
              </p>
              {metric.periodEnd ? (
                <p className="small muted">
                  {t("figures.periodEnded", {
                    date: formatIsoDate(metric.periodEnd, i18n.language),
                  })}
                </p>
              ) : null}
              <MetricGuide metricId={metric.metric} />
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
