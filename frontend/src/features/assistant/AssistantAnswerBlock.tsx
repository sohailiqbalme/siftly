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

function AnswerBody({ text }: { text: string }) {
  const cleaned = plainDisplayText(text);
  const lines = cleaned
    .split(/\n+/)
    .map((line) => line.trim())
    .filter((line) => line !== "");
  if (lines.length <= 1) {
    return <p>{cleaned}</p>;
  }
  const blocks: ({ kind: "p"; text: string } | { kind: "ul"; items: string[] })[] = [];
  for (const line of lines) {
    if (line.startsWith("• ")) {
      const item = line.slice(2).trim();
      const prev = blocks[blocks.length - 1];
      if (prev && prev.kind === "ul") {
        prev.items.push(item);
      } else {
        blocks.push({ kind: "ul", items: [item] });
      }
    } else {
      blocks.push({ kind: "p", text: line });
    }
  }
  return (
    <div className="stack">
      {blocks.map((block, index) =>
        block.kind === "ul" ? (
          <ul key={index} className="stack">
            {block.items.map((item, itemIdx) => (
              <li key={itemIdx}>{item}</li>
            ))}
          </ul>
        ) : (
          <p key={index}>{block.text}</p>
        ),
      )}
    </div>
  );
}

/** The answer to one question: text, evidence chips for its figures, the
 * verifier badge, and — when the verifier failed or the reply is the
 * fixed advice reply — the company's verified figures from getPeers.
 * The advice reply carries the explicit isAdvice flag and never shows
 * the verifier badge: it verified no figures. */
export function AssistantAnswerBlock({
  answer,
  peers,
  onOpenEvidence,
}: {
  answer: AssistantAnswerWithFlag;
  peers: PeerMetric[] | null;
  /** Inline evidence: clicking a cited chip opens its source panel. */
  onOpenEvidence?: (index: number) => void;
}) {
  const { t, i18n } = useTranslation();
  const showVerified = answer.isAdvice || !answer.verifierPassed;
  const verified = (peers ?? []).filter(isVerifiedMetric);
  return (
    <div className="stack">
      <AnswerBody text={answer.text} />
      {answer.figures.length > 0 ? (
        <details>
          <summary>{t("assistant.citationsHeading")}</summary>
          <div className="row">
            {answer.figures.map((figure, index) => (
              <EvidenceChip
                key={`${figure.source}-${index}`}
                source={figure.source}
                filedDate={figure.filedDate}
                onOpen={onOpenEvidence ? () => onOpenEvidence(index) : undefined}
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
