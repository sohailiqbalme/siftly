import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import {
  getMacro,
  getPublicCompanyTrace,
  listCompanies,
  type MacroData,
  type PublicCompanyTrace,
} from "../../api/client";
import type { PeerMetric } from "../../api/types";
import { EvidenceDrawer, type EvidenceTraceDetail } from "../../components/EvidenceDrawer";
import { formatMacroValue } from "../../components/formatNumber";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { NavSvg } from "../shell/NavSvg";
import type { View } from "../shell/views";
import { HeroTraceFigure } from "./HeroTraceFigure";
import { buildHeroTraceScene, buildInspectorDetail } from "./heroTraceModel";

interface LiveMetric {
  metric: PeerMetric;
  ticker: string;
  companyName: string;
}

/**
 * FE-06 Landing Page (Concept A: "Trace the numbers."):
 * - Hero with 60px technical grid, lime + indigo ambient glows, grain, single
 *   <h1> "Trace the numbers.", interactive HTML filing excerpt, dynamically routed
 *   SVG source connector, dark glass calculation card, and EvidenceDrawer.
 * - Research tools 4-track bento ("Look beyond the price.") backed by live
 *   macro/peer reads or honest local guidance.
 * - Concave #ebebe8 cream methodology ("From filing to figure.") with sticky
 *   editorial heading, three numbered disclosures (first open by default), and
 *   searchable FAQ disclosure list.
 */
export function LandingPage({
  user,
  onNavigate,
  onOpenSurface,
}: {
  user: { name: string } | null;
  onNavigate: (view: View) => void;
  onOpenSurface?: (slug: string) => void;
  onSelectCompany?: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [trace, setTrace] = useState<PublicCompanyTrace | null>(null);
  const [selectedMetricId, setSelectedMetricId] = useState<string | null>(null);
  const [macro, setMacro] = useState<MacroData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [drawerDetail, setDrawerDetail] = useState<EvidenceTraceDetail | null>(null);
  const [faqQuery, setFaqQuery] = useState("");
  const methodRef = useRef<HTMLElement>(null);
  const requestSeqRef = useRef(0);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const reqId = requestSeqRef.current + 1;
    requestSeqRef.current = reqId;
    void (async () => {
      const [macroResult, companiesResult] = await Promise.allSettled([
        getMacro(),
        listCompanies(),
      ]);
      if (!active || requestSeqRef.current !== reqId) return;

      let hadFailure = false;
      if (macroResult.status === "fulfilled") {
        setMacro(macroResult.value);
      } else {
        hadFailure = true;
      }

      if (companiesResult.status === "fulfilled") {
        let resolvedTrace: PublicCompanyTrace | null = null;
        for (const candidate of companiesResult.value.slice(0, 5)) {
          if (!active || requestSeqRef.current !== reqId) return;
          try {
            const fetched = await getPublicCompanyTrace(candidate.ticker, controller.signal);
            if (!active || requestSeqRef.current !== reqId) return;
            if (fetched && (fetched.metrics.length > 0 || fetched.statements.length > 0)) {
              resolvedTrace = fetched;
              if (fetched.metrics.some((m) => m.status === "computed" && m.value !== null)) {
                break;
              }
            }
          } catch {
            if (!controller.signal.aborted) hadFailure = true;
            continue;
          }
        }
        if (active && requestSeqRef.current === reqId) {
          setTrace(resolvedTrace);
          setSelectedMetricId(null);
        }
      } else {
        hadFailure = true;
      }

      if (active && requestSeqRef.current === reqId) {
        setError(hadFailure);
        setLoading(false);
      }
    })();
    return () => {
      active = false;
      controller.abort();
    };
  }, [attempt]);

  const scene = useMemo(
    () => buildHeroTraceScene(trace, selectedMetricId),
    [trace, selectedMetricId],
  );

  const activeOption =
    scene.options.find((opt) => opt.metric.metricId === selectedMetricId) ??
    scene.options[0] ??
    null;

  const treasury10y = macro?.indicators.find((item) => item.id === "treasury_10y") ?? null;
  const treasury2y = macro?.indicators.find((item) => item.id === "treasury_2y") ?? null;
  const spreadIndicator =
    macro?.indicators.find((item) => item.id === "treasury_10y_2y_spread") ?? null;

  const live: LiveMetric | null = useMemo(() => {
    if (!trace || trace.peers.length === 0) return null;
    const valued =
      trace.peers.find((m) => m.companyValue !== null && m.median !== null) ??
      trace.peers.find((m) => m.companyValue !== null);
    return valued ? { metric: valued, ticker: trace.ticker, companyName: trace.companyName } : null;
  }, [trace]);

  const liveSlug = live ? metricSlug(live.metric.metric) : null;
  const liveMetricTitle = live
    ? liveSlug
      ? t(`figures.metrics.${liveSlug}.name`)
      : live.metric.label
    : "";
  const liveFormattedValue =
    live && live.metric.companyValue !== null
      ? formatMetricValue(live.metric.metric, live.metric.companyValue, live.metric.unit ?? "", {
          language: i18n.language,
          scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
        })
      : null;

  const openHeroEvidence = (focusCalculation = false) => {
    setDrawerDetail(
      buildInspectorDetail(scene, activeOption, focusCalculation, (key, vars) =>
        vars ? t(key, vars) : t(key),
      ),
    );
  };

  const openBentoEvidence = () => {
    if (live && liveFormattedValue) {
      const inputs: Record<string, string> = {
        company: `${live.companyName} (${live.ticker})`,
      };
      if (live.metric.median !== null) {
        inputs.peer_median = formatMetricValue(
          live.metric.metric,
          live.metric.median,
          live.metric.unit ?? "",
          {
            language: i18n.language,
            scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
          },
        );
      }
      setDrawerDetail({
        title: `${live.ticker} · ${liveMetricTitle}`,
        valueText: liveFormattedValue,
        statusLabel: t("evidence.outputCalculated"),
        periodEnd: live.metric.periodEnd ?? null,
        source: live.metric.source || t("analysis.notAvailable"),
        filingOrField: live.metric.source ? "10-K / 10-Q" : t("analysis.notAvailable"),
        inputs,
        limitation: liveSlug ? t(`figures.metrics.${liveSlug}.read`) : t("evidence.defaultLimit"),
      });
      return;
    }
    openHeroEvidence(true);
  };

  const openMacroCalculation = () => {
    if (treasury10y && treasury2y) {
      const tenVal = Number(treasury10y.value);
      const twoVal = Number(treasury2y.value);
      const spreadVal = spreadIndicator
        ? Number(spreadIndicator.value)
        : Number((tenVal - twoVal).toFixed(2));
      setDrawerDetail({
        title: t("cover.fe06MacroCardTitle"),
        valueText: `${formatMacroValue(spreadVal)} pp`,
        unitText: t("market.macroUnits.percentage_points"),
        statusLabel: t("evidence.outputCalculated"),
        periodEnd: treasury10y.observedOn ?? treasury10y.period,
        source: treasury10y.source,
        filingOrField: treasury10y.period,
        formula: "10-year yield − 2-year yield = spread (percentage points)",
        inputs: {
          treasury_10y: `${formatMacroValue(tenVal)}%`,
          treasury_2y: `${formatMacroValue(twoVal)}%`,
        },
        limitation: t("market.macroDerivedNote"),
      });
      return;
    }
    openHeroEvidence(true);
  };

  const faqs = [1, 2, 3, 4] as const;
  const visibleFaqs = faqs.filter((item) => {
    const needle = faqQuery.trim().toLowerCase();
    return (
      !needle ||
      t(`landing.faq${item}Q`).toLowerCase().includes(needle) ||
      t(`landing.faq${item}A`).toLowerCase().includes(needle)
    );
  });

  const y10 = treasury10y ? Number(treasury10y.value) : null;
  const y2 = treasury2y ? Number(treasury2y.value) : null;
  const spreadNum =
    spreadIndicator && Number.isFinite(Number(spreadIndicator.value))
      ? Number(spreadIndicator.value)
      : y10 !== null && y2 !== null
        ? y10 - y2
        : null;
  const maxYield = y10 !== null && y2 !== null ? Math.max(y10, y2, 1) : 1;

  const eyebrowText =
    scene.marketCode === "PK"
      ? t("cover.fe06ConceptEyebrowMarkets")
      : scene.marketCode === "US"
        ? t("cover.fe06ConceptEyebrowUS")
        : t("cover.fe06ConceptEyebrow");

  return (
    <div className="landing-page">
      <section className="hero noise" aria-label={eyebrowText}>
        <div className="hero-lower-glow" aria-hidden="true" />
        <div className="in hero-grid">
          <div className="hero-copy">
            <div className="kicker-row">
              <p className="kicker">{eyebrowText}</p>
              <button
                type="button"
                className="kicker-coverage-link"
                onClick={() => onNavigate("sources")}
              >
                {t("cover.fe06KickerCoverage")}
              </button>
            </div>

            <h1 className="hero-title">
              {t("cover.fe06ConceptTitlePrefix")} <br />
              <em>{t("cover.fe06ConceptTitleEmphasis")}</em>
            </h1>

            <p className="hero-subtitle">{t("cover.fe06ConceptSubtitle")}</p>

            {user ? (
              <p className="hero-user-note">{t("cover.signedInText", { name: user.name })}</p>
            ) : null}

            <div className="hero-actions">
              <button
                type="button"
                className="primary-cta"
                onClick={() => (onOpenSurface ? onOpenSurface("") : onNavigate("workspace"))}
              >
                <span>{t("cover.fe06ConceptPrimaryCta")}</span>
                <NavSvg name="arrow-up-right" size={18} />
              </button>
              <button type="button" className="hero-link" onClick={() => openHeroEvidence(false)}>
                <NavSvg name="file-text" size={17} />
                <span>{t("cover.fe06ConceptSecondaryCta")}</span>
              </button>
            </div>
          </div>

          <HeroTraceFigure
            scene={scene}
            activeOption={activeOption}
            selectedMetricId={selectedMetricId}
            loading={loading}
            error={error}
            onSelectMetric={(id) => setSelectedMetricId(id)}
            onInspect={(focusCalc) => openHeroEvidence(focusCalc)}
            onLearn={() => onNavigate("learn")}
            onRetry={() => {
              setLoading(true);
              setError(false);
              setAttempt((c) => c + 1);
            }}
          />
        </div>
      </section>

      <section className="bento-section in" id="explore" aria-label={t("cover.fe06ToolsKicker")}>
        <p className="kicker">{t("cover.fe06ToolsKicker")}</p>
        <h2 className="section-display-heading">{t("cover.fe06ToolsHeading")}</h2>

        <div className="bento">
          <article className="feature-card bento-wide bento-tall">
            <div className="spread" style={{ width: "100%" }}>
              <span className="tiny">{t("cover.fe06MacroCardTag")}</span>
              <NavSvg name="activity" size={20} />
            </div>
            {y10 !== null && y2 !== null && spreadNum !== null ? (
              <>
                <h3>{t("cover.fe06MacroCardTitle")}</h3>
                <p>
                  {t("cover.fe06MacroCardGap", {
                    spread: formatMacroValue(spreadNum),
                  })}
                </p>
                <div className="yield-meter">
                  <div className="yield-meter-row">
                    <span>2 yr</span>
                    <i style={{ width: `${Math.min(100, Math.round((y2 / maxYield) * 85))}%` }} />
                    <strong data-numeric="">
                      <bdi>{formatMacroValue(y2)}%</bdi>
                    </strong>
                  </div>
                  <div className="yield-meter-row">
                    <span>10 yr</span>
                    <i style={{ width: `${Math.min(100, Math.round((y10 / maxYield) * 85))}%` }} />
                    <strong data-numeric="">
                      <bdi>{formatMacroValue(y10)}%</bdi>
                    </strong>
                  </div>
                </div>
                <span className="tiny">
                  {treasury10y?.source} ·{" "}
                  {formatIsoDate(
                    treasury10y?.observedOn ?? treasury10y?.period ?? "",
                    i18n.language,
                  )}
                </span>
                <button type="button" className="card-action-btn" onClick={openMacroCalculation}>
                  <span>{t("cover.fe06SeeCalculation")}</span>
                  <NavSvg name="arrow-right" size={16} />
                </button>
              </>
            ) : live && liveFormattedValue ? (
              <>
                <h3>
                  {live.ticker} · {liveMetricTitle}
                </h3>
                <p>
                  {liveSlug
                    ? t(`figures.metrics.${liveSlug}.meaning`)
                    : t("cover.fe06GuideCardBody")}
                </p>
                <div className="yield-meter">
                  <div className="yield-meter-row">
                    <span>{live.ticker}</span>
                    <i style={{ width: "68%" }} />
                    <strong data-numeric="">
                      <bdi>{liveFormattedValue}</bdi>
                    </strong>
                  </div>
                  {live.metric.median !== null ? (
                    <div className="yield-meter-row">
                      <span>{t("analysis.peerMedian")}</span>
                      <i style={{ width: "62%" }} />
                      <strong data-numeric="">
                        <bdi>
                          {formatMetricValue(
                            live.metric.metric,
                            live.metric.median,
                            live.metric.unit ?? "",
                            {
                              language: i18n.language,
                              scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                            },
                          )}
                        </bdi>
                      </strong>
                    </div>
                  ) : null}
                </div>
                <span className="tiny">{live.metric.source || t("analysis.notAvailable")}</span>
                <button type="button" className="card-action-btn" onClick={openBentoEvidence}>
                  <span>{t("cover.fe06SeeCalculation")}</span>
                  <NavSvg name="arrow-right" size={16} />
                </button>
              </>
            ) : (
              <>
                <h3>{t("cover.fe06MacroCardFallbackTitle")}</h3>
                <p>{t("cover.fe06MacroCardEmpty")}</p>
                <button
                  type="button"
                  className="card-action-btn"
                  onClick={() => onNavigate("market")}
                >
                  <span>{t("nav.market")}</span>
                  <NavSvg name="arrow-right" size={16} />
                </button>
              </>
            )}
          </article>

          <article className="feature-card bento-tall">
            <NavSvg name="shield-check" size={23} />
            <h3>{t("cover.fe06CheckSourceTitle")}</h3>
            <p>{t("cover.fe06CheckSourceBody")}</p>
            <div className="source-checklist">
              <span>
                <NavSvg name="file-text" size={16} />
                {t("cover.fe06Checklist1")}
              </span>
              <span>
                <NavSvg name="layers" size={16} />
                {t("cover.fe06Checklist2")}
              </span>
              <span>
                <NavSvg name="scale" size={16} />
                {t("cover.fe06Checklist3")}
              </span>
            </div>
            <button type="button" className="card-action-btn" onClick={() => onNavigate("docs")}>
              <span>{t("cover.fe06SourceGuideBtn")}</span>
              <NavSvg name="arrow-right" size={16} />
            </button>
          </article>

          <article className="feature-card bento-lime noise">
            <NavSvg name="sliders-horizontal" size={23} />
            <h3>{t("cover.fe06ScreenerTitle")}</h3>
            <p>{t("cover.fe06ScreenerBody")}</p>
            <button
              type="button"
              className="card-action-btn"
              onClick={() => (onOpenSurface ? onOpenSurface("screener") : onNavigate("workspace"))}
            >
              <span>{t("cover.fe06ExploreFilters")}</span>
              <NavSvg name="arrow-up-right" size={16} />
            </button>
          </article>

          <article className="feature-card">
            <NavSvg name="scale" size={23} />
            <h3>{t("cover.fe06PeersTitle")}</h3>
            <p>{t("cover.fe06PeersBody")}</p>
            <button type="button" className="card-action-btn" onClick={() => onNavigate("peers")}>
              <span>{t("cover.fe06ViewMethod")}</span>
              <NavSvg name="arrow-right" size={16} />
            </button>
          </article>
        </div>
      </section>

      <section
        id="method"
        ref={methodRef}
        className="method"
        aria-label={t("cover.fe06MethodKicker")}
      >
        <div className="in method-grid">
          <div className="method-sticky">
            <p className="kicker">{t("cover.fe06MethodKicker")}</p>
            <h2>
              {t("cover.fe06MethodTitlePrefix")} <em>{t("cover.fe06MethodTitleEmphasis")}</em>
            </h2>
            <p className="method-intro">{t("landing.howSub")}</p>
            <div className="method-links">
              <button type="button" className="outline" onClick={() => onNavigate("sources")}>
                {t("nav.sources")}
              </button>
              <button type="button" className="outline" onClick={() => onNavigate("docs")}>
                {t("nav.docs")}
              </button>
              <button type="button" className="outline" onClick={() => onNavigate("learn")}>
                {t("nav.learn")}
              </button>
            </div>
          </div>

          <div className="method-list">
            <details open className="method-item">
              <summary>
                <span>01</span>
                <strong>{t("cover.fe06Step1Title")}</strong>
                <NavSvg name="plus" size={18} className="method-plus" />
              </summary>
              <p>{t("cover.fe06Step1Body")}</p>
            </details>

            <details className="method-item">
              <summary>
                <span>02</span>
                <strong>{t("cover.fe06Step2Title")}</strong>
                <NavSvg name="plus" size={18} className="method-plus" />
              </summary>
              <p>{t("cover.fe06Step2Body")}</p>
            </details>

            <details className="method-item">
              <summary>
                <span>03</span>
                <strong>{t("cover.fe06Step3Title")}</strong>
                <NavSvg name="plus" size={18} className="method-plus" />
              </summary>
              <p>{t("cover.fe06Step3Body")}</p>
            </details>

            <div className="method-faq-box">
              <div className="spread method-faq-head">
                <h3>{t("landing.faqHeading")}</h3>
                <label className="method-faq-search">
                  <span className="visually-hidden">{t("landing.faqSearchLabel")}</span>
                  <input
                    type="search"
                    value={faqQuery}
                    placeholder={t("landing.faqSearchLabel")}
                    aria-label={t("landing.faqSearchLabel")}
                    onChange={(event) => setFaqQuery(event.target.value)}
                  />
                </label>
              </div>
              {visibleFaqs.length === 0 ? (
                <p role="status" className="small">
                  {t("landing.faqNoMatch")}
                </p>
              ) : (
                visibleFaqs.map((item) => (
                  <details
                    key={item}
                    id={`faq-${item}`}
                    className="method-item"
                    open={faqQuery.trim() !== ""}
                  >
                    <summary>
                      <span>{`Q${item}`}</span>
                      <strong>{t(`landing.faq${item}Q`)}</strong>
                      <NavSvg name="plus" size={18} className="method-plus" />
                    </summary>
                    <p>{t(`landing.faq${item}A`)}</p>
                  </details>
                ))
              )}
            </div>
          </div>
        </div>
      </section>

      {drawerDetail ? (
        <EvidenceDrawer detail={drawerDetail} onClose={() => setDrawerDetail(null)} />
      ) : null}
    </div>
  );
}
