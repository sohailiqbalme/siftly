import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getPeers, listCompanies } from "../../api/client";
import type { PeerMetric } from "../../api/types";
import { formatIsoDate } from "@siftly/shared";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { Icon } from "../../components/Icon";
import { NumberLine } from "../../components/NumberLine";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { LeafMark } from "../shell/LeafMark";
import {
  ADVICE_COUNT,
  CANDIDATE_COMPANY_COUNT,
  RISK_RULE_COUNT,
  TARGET_EVIDENCE_PERCENT,
  TARGET_QUESTION_COUNT,
  TARGET_VERIFIER_PERCENT,
} from "./productCounts";
import type { View } from "../shell/views";

interface LiveMetric {
  metric: PeerMetric;
  ticker: string;
  companyName: string;
}

/**
 * Landing page (brief section 6, standing rules applied): no project
 * identity, no staged figures. The hero fragment is a real company
 * number line from the backend or a fail-closed Not available with
 * Retry. Stat band counts are the documented product counts in
 * productCounts.ts, with the formula count derived from the i18n
 * docs.formulas catalogue so it cannot drift from what is published.
 */
export function LandingPage({
  user,
  onNavigate,
}: {
  user: { name: string } | null;
  onNavigate: (view: View) => void;
}) {
  const { t, i18n } = useTranslation();
  const [live, setLive] = useState<LiveMetric | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const howRef = useRef<HTMLElement>(null);

  const handleRetry = () => {
    setLoading(true);
    setError(null);
    setLive(null);
    setAttempt((count) => count + 1);
  };

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const companies = await listCompanies();
        const flagship = ["AVGO", "AAPL", "MSFT", "NVDA", "META"];
        const ordered = [
          ...flagship
            .map((tkr) => companies.find((c) => c.ticker === tkr))
            .filter((c): c is NonNullable<typeof c> => Boolean(c)),
          ...companies.filter((c) => !flagship.includes(c.ticker)),
        ];
        let fallback: LiveMetric | null = null;
        for (const candidate of ordered) {
          try {
            const metrics = await getPeers(candidate.ticker);
            const comparable = metrics.find(
              (metric) =>
                metric.companyValue !== null &&
                metric.median !== null &&
                metric.peers.filter((peer) => peer.value !== null).length >= 3,
            );
            if (comparable && active) {
              setLive({
                metric: comparable,
                ticker: candidate.ticker,
                companyName: candidate.name,
              });
              return;
            }
            if (!fallback) {
              const valued = metrics.find((metric) => metric.companyValue !== null);
              if (valued) {
                fallback = {
                  metric: valued,
                  ticker: candidate.ticker,
                  companyName: candidate.name,
                };
              }
            }
          } catch {
            continue;
          }
        }
        if (fallback && active) {
          setLive(fallback);
          return;
        }
        throw new ApiError({ code: "not_available", message: "" }, 0);
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError ? err : new ApiError({ code: "not_available", message: "" }, 0),
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [attempt]);

  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as {
    name: string;
    measures: string;
    formula: string;
  }[];
  const steps = [1, 2, 3, 4] as const;
  const principles = [1, 2, 3, 4] as const;
  const faqs = [1, 2, 3, 4] as const;
  const [faqQuery, setFaqQuery] = useState("");
  const visibleFaqs = faqs.filter((item) => {
    const needle = faqQuery.trim().toLowerCase();
    return (
      !needle ||
      t(`landing.faq${item}Q`).toLowerCase().includes(needle) ||
      t(`landing.faq${item}A`).toLowerCase().includes(needle)
    );
  });

  return (
    <div className="landing screen">
      <section className="hero-grid" aria-label={t("landing.kicker")}>
        <div>
          <p className="label-caps">{t("landing.kicker")}</p>
          <h1 className="hero-headline">{t("brand.motto")}</h1>
          <p className="hero-sub">{t("landing.sub")}</p>
          {user ? (
            <>
              <p className="muted">{t("cover.signedInText", { name: user.name })}</p>
              <div className="row">
                <button type="button" className="btn-accent" onClick={() => onNavigate("search")}>
                  <Icon name="search" size={18} /> {t("landing.signedInSearch")}
                </button>
                <button type="button" className="btn-ghost" onClick={() => onNavigate("docs")}>
                  <Icon name="book" size={18} /> {t("nav.docs")}
                </button>
              </div>
            </>
          ) : (
            <div className="row">
              <button type="button" className="btn-accent" onClick={() => onNavigate("register")}>
                {t("landing.createAccount")}
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => howRef.current?.scrollIntoView({ behavior: "smooth" })}
              >
                {t("landing.howItWorks")}
              </button>
            </div>
          )}
          <p className="hero-trust mt-18">{t("landing.trustLine")}</p>
        </div>

        <div className="hero-frame">
          <div className="hero-frame-body stack">
            <div className="row-between">
              <h2 className="hero-live-heading">{t("landing.liveHeading")}</h2>
              {live ? <span className="badge badge-mint">{live.ticker}</span> : null}
            </div>
            {loading ? (
              <LoadingSkeleton lines={3} label={t("common.loading")} />
            ) : error ? (
              <ErrorState
                message={error.displayMessage((key: string) => t(key), i18n.language)}
                requestId={error.requestId !== "-" ? error.requestId : undefined}
                retryLabel={t("common.retry")}
                onRetry={handleRetry}
              />
            ) : live ? (
              <NumberLine
                label={
                  metricSlug(live.metric.metric)
                    ? t(`figures.metrics.${metricSlug(live.metric.metric)}.name`)
                    : live.metric.label
                }
                companyTicker={live.ticker}
                companyName={live.companyName}
                companyValue={live.metric.companyValue}
                peers={live.metric.peers}
                median={live.metric.median}
                min={live.metric.min}
                max={live.metric.max}
                trail={live.metric.trail}
                source="SEC EDGAR"
                filedDate={null}
                formatValue={(value) =>
                  formatMetricValue(live.metric.metric, value, live.metric.unit ?? "", {
                    language: i18n.language,
                    scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                  })
                }
                meaning={
                  metricSlug(live.metric.metric)
                    ? t(`figures.metrics.${metricSlug(live.metric.metric)}.meaning`)
                    : null
                }
                read={
                  metricSlug(live.metric.metric)
                    ? t(`figures.metrics.${metricSlug(live.metric.metric)}.read`)
                    : null
                }
                periodLabel={
                  live.metric.periodEnd
                    ? t("figures.periodEnded", {
                        date: formatIsoDate(live.metric.periodEnd, i18n.language),
                      })
                    : undefined
                }
              />
            ) : null}
            <p className="muted small">{t("landing.liveNote")}</p>
          </div>
        </div>
      </section>

      <section className="stat-band" aria-label={t("landing.statFormulas")}>
        <div>
          <span className="stat-number">{CANDIDATE_COMPANY_COUNT}</span>
          <span className="stat-label">{t("landing.statCompanies")}</span>
        </div>
        <div>
          <span className="stat-number">{formulas.length}</span>
          <span className="stat-label">{t("landing.statFormulas")}</span>
        </div>
        <div>
          <span className="stat-number">{RISK_RULE_COUNT}</span>
          <span className="stat-label">{t("landing.statRules")}</span>
        </div>
        <div>
          <span className="stat-number">{ADVICE_COUNT}</span>
          <span className="stat-label">{t("landing.statAdvice")}</span>
        </div>
      </section>

      <section className="landing-section" ref={howRef} aria-label={t("landing.howHeading")}>
        <h2>{t("landing.howHeading")}</h2>
        <p className="muted">{t("landing.howSub")}</p>
        <div className="steps-grid">
          {steps.map((step) => (
            <article key={step} className="step-card">
              <p className="step-marker">
                <LeafMark size={18} /> 0{step}
              </p>
              <h3>{t(`landing.step${step}Title`)}</h3>
              <p className="muted">{t(`landing.step${step}Body`)}</p>
              {step === 1 ? <span className="evidence-chip">SEC EDGAR · 10-K / 10-Q</span> : null}
              {step === 2 && formulas[0] ? (
                <p className="mono small">{formulas[0].formula}</p>
              ) : null}
              {step === 3 ? (
                <span className="evidence-chip">
                  {t("analysis.peerMin")} · {t("analysis.peerMedian")} · {t("analysis.peerMax")}
                </span>
              ) : null}
              {step === 4 ? (
                <span className="verifier-badge">
                  <Icon name="check" size={14} /> {t("company.verifierPassed")}
                </span>
              ) : null}
            </article>
          ))}
        </div>
      </section>

      <section className="principle-band" aria-label={t("landing.principlesHeading")}>
        <h2>{t("landing.principlesHeading")}</h2>
        <p>{t("landing.principlesSub")}</p>
        <div className="principles-grid">
          {principles.map((item) => (
            <article key={item} className="principle">
              <h3 className="inherit-color">{t(`landing.principle${item}Title`)}</h3>
              <p>{t(`landing.principle${item}Body`)}</p>
            </article>
          ))}
        </div>
        <div className="principle-stats">
          <span>
            {CANDIDATE_COMPANY_COUNT} / {formulas.length} / {RISK_RULE_COUNT}
          </span>
          <span>
            {TARGET_QUESTION_COUNT} {t("landing.targetQuestions")}
          </span>
          <span>
            ≥{TARGET_VERIFIER_PERCENT}% {t("landing.targetVerifier")}
          </span>
          <span>
            ≥{TARGET_EVIDENCE_PERCENT}% {t("landing.targetEvidence")}
          </span>
          <span>EN + اردو</span>
        </div>
        <p className="small mt-12">{t("landing.targetLabel")}</p>
      </section>

      <section className="landing-section" aria-label={t("landing.learnHeading")}>
        <h2>{t("landing.learnHeading")}</h2>
        <p className="muted">{t("landing.learnSub")}</p>
        <ul className="learn-list">
          {formulas.slice(0, 4).map((formula) => (
            <li key={formula.name} className="row-between">
              <span>{formula.name}</span>
              <span className="muted">{formula.measures}</span>
            </li>
          ))}
        </ul>
        <p className="mt-18">
          <button type="button" className="btn-ghost" onClick={() => onNavigate("learn")}>
            {t("landing.learnViewAll")} <Icon name="arrow-right" size={16} />
          </button>
        </p>
      </section>

      <section className="landing-section" aria-label={t("landing.assistantHeading")}>
        <div className="landing-assistant-split">
          <div className="stack">
            <h2>{t("landing.assistantHeading")}</h2>
            <p className="muted">{t("landing.assistantSub")}</p>
          </div>
          <div className="assistant-fragment stack">
            <p className="chat-bubble-user">{t("landing.assistantQuestion")}</p>
            <p className="chat-bubble-assistant">{t("assistant.adviceReply")}</p>
            <p className="chat-bubble-assistant" lang="ur" dir="rtl">
              {t("landing.assistantUrduLine")}
            </p>
            <p>
              <span className="verifier-badge">
                <Icon name="check" size={14} /> {t("company.verifierPassed")}
              </span>
            </p>
          </div>
        </div>
      </section>

      <section className="landing-section" aria-label={t("landing.sourcesHeading")}>
        <h2>{t("landing.sourcesHeading")}</h2>
        <p className="muted">{t("landing.sourcesSub")}</p>
        <div className="sources-landing-grid">
          <article className="panel">
            <h3>{t("landing.sourceEdgarTitle")}</h3>
            <p className="muted">{t("landing.sourceEdgarBody")}</p>
          </article>
          <article className="panel">
            <h3>{t("landing.sourceMacroTitle")}</h3>
            <p className="muted">{t("landing.sourceMacroBody")}</p>
          </article>
          <article className="panel">
            <h3>{t("landing.sourcePriceTitle")}</h3>
            <p className="muted">{t("landing.sourcePriceBody")}</p>
          </article>
          <article className="panel">
            <h3>{t("landing.limitsTitle")}</h3>
            <p className="muted">{t("landing.limitsBody")}</p>
          </article>
          <article className="panel">
            <h3>{t("landing.evaluationHeading")}</h3>
            <p className="muted">{t("landing.evaluationBody")}</p>
          </article>
        </div>
      </section>

      <section className="faq-list landing-section" aria-label={t("landing.faqHeading")}>
        <h2>{t("landing.faqHeading")}</h2>
        <label className="ws-field">
          <span>{t("landing.faqSearchLabel")}</span>
          <input
            type="search"
            value={faqQuery}
            maxLength={120}
            onChange={(event) => setFaqQuery(event.target.value)}
          />
        </label>
        {visibleFaqs.length === 0 ? <p role="status">{t("landing.faqNoMatch")}</p> : null}
        {visibleFaqs.map((item) => (
          <details key={item} id={`faq-${item}`} open={faqQuery.trim() !== ""}>
            <summary>{t(`landing.faq${item}Q`)}</summary>
            <p className="muted">{t(`landing.faq${item}A`)}</p>
          </details>
        ))}
      </section>

      <section className="final-cta" aria-label={t("landing.finalBody")}>
        <LeafMark size={36} />
        {user ? (
          <>
            <h2>{t("landing.finalHeading")}</h2>
            <p className="muted">{t("landing.finalBody")}</p>
            <div className="row system-actions">
              <button type="button" className="btn-accent" onClick={() => onNavigate("companies")}>
                {t("nav.companies")}
              </button>
              <button type="button" className="btn-ghost" onClick={() => onNavigate("peers")}>
                {t("nav.peers")}
              </button>
            </div>
          </>
        ) : (
          <>
            <h2>{t("landing.finalHeading")}</h2>
            <p className="muted">{t("landing.finalBody")}</p>
            <button type="button" className="btn-accent" onClick={() => onNavigate("register")}>
              {t("landing.createAccount")}
            </button>
          </>
        )}
      </section>
    </div>
  );
}
