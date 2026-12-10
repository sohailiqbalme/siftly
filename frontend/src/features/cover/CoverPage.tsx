import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getPeers, listCompanies } from "../../api/client";
import type { PeerMetric } from "../../api/types";
import { formatNumber } from "../../components/formatNumber";
import { Icon } from "../../components/Icon";
import { NumberLine } from "../../components/NumberLine";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Public cover page (FR-20, v3): what the system does, how it works, its
 * limits and the login call to action — plus one live number line from the
 * real backend. On mount the listed companies are tried in turn and the
 * first peer metric with a value is shown. When no metric has a value (or
 * the backend cannot be reached) the page fails closed with "Not
 * available" and Retry; it never shows a guessed number.
 */
interface CoverPageProps {
  user: { name: string } | null;
  onGoToLogin: () => void;
  onGoToRegister: () => void;
  onGoToSearch: () => void;
  onGoToDocs: () => void;
}

interface LiveMetric {
  metric: PeerMetric;
  ticker: string;
  companyName: string;
}

export function CoverPage({
  user,
  onGoToLogin,
  onGoToRegister,
  onGoToSearch,
  onGoToDocs,
}: CoverPageProps) {
  const { t, i18n } = useTranslation();
  const steps = t("cover.v3steps", { returnObjects: true }) as unknown as string[];
  const sourceCards = t("sources.cards", { returnObjects: true }) as unknown as {
    name: string;
  }[];
  const [live, setLive] = useState<LiveMetric | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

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
        // Try each candidate in turn: the first company may hold no
        // ingested report or valued metric while a later one does. Only
        // when no candidate yields a metric with a value does the cover
        // fail closed.
        for (const candidate of companies) {
          try {
            const metrics = await getPeers(candidate.ticker);
            const valued = metrics.find((metric) => metric.companyValue !== null);
            if (valued && active) {
              setLive({ metric: valued, ticker: candidate.ticker, companyName: candidate.name });
              return;
            }
          } catch {
            // This candidate cannot load: try the next one.
            continue;
          }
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

  return (
    <section className="screen" aria-label={t("cover.v3heading")}>
      <div className="hero-grid">
        <div className="clay-card stack">
          <div className="row">
            <span className="badge badge-indigo">{t("app.brandTagline")}</span>
            <span className="badge badge-cyan">{t("coverHighlights.pipelineTitle")}</span>
          </div>

          <h2 className="hero-headline hero-accent">{t("cover.v3heading")}</h2>
          <p className="muted">{t("cover.v3subheading")}</p>

          <ol className="stack">
            {steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>

          <div className="stack">
            <h3>{t("cover.loginHeading")}</h3>
            {user ? (
              <>
                <p className="muted">{t("cover.signedInText", { name: user.name })}</p>
                <div className="row">
                  <button type="button" className="btn-accent" onClick={onGoToSearch}>
                    <Icon name="search" size={18} /> {t("nav.search")}
                  </button>
                  <button type="button" className="pill" onClick={onGoToDocs}>
                    <Icon name="book" size={18} /> {t("nav.docs")}
                  </button>
                </div>
              </>
            ) : (
              <>
                <p className="muted">{t("cover.loginText")}</p>
                <div className="row">
                  <button type="button" className="btn-accent" onClick={onGoToRegister}>
                    <Icon name="user" size={18} /> {t("auth.createAccount")}
                  </button>
                  <button type="button" className="pill" onClick={onGoToLogin}>
                    <Icon name="user" size={18} /> {t("auth.signIn")}
                  </button>
                  <button type="button" className="pill" onClick={onGoToDocs}>
                    <Icon name="book" size={18} /> {t("nav.docs")}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>

        <div className="glass-panel stack">
          <div className="row-between">
            <h3>{t("cover.liveNumberLine")}</h3>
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
              label={live.metric.label}
              companyTicker={live.ticker}
              companyName={live.companyName}
              companyValue={live.metric.companyValue}
              peers={live.metric.peers}
              median={live.metric.median}
              min={live.metric.min}
              max={live.metric.max}
              trail={live.metric.trail}
              source={sourceCards[0]?.name ?? ""}
              filedDate={null}
              formatValue={(value) => formatNumber(value)}
            />
          ) : null}

          <div className="panel">
            <h3>{t("cover.whatHeading")}</h3>
            <p className="muted small">{t("cover.whatText")}</p>
          </div>

          <div className="panel">
            <h3>{t("cover.limitsHeading")}</h3>
            <p className="muted small">{t("cover.limitsText")}</p>
          </div>
        </div>
      </div>

      <div className="card-grid-wide">
        <article className="clay-card clay-card-interactive stack">
          <div className="row">
            <span className="badge badge-indigo">
              <Icon name="chart" size={16} /> 26
            </span>
            <h3>{t("coverHighlights.metricsTitle")}</h3>
          </div>
          <p className="muted">{t("coverHighlights.metricsBody")}</p>
        </article>

        <article className="clay-card clay-card-interactive stack">
          <div className="row">
            <span className="badge badge-coral">
              <Icon name="table" size={16} /> 8
            </span>
            <h3>{t("coverHighlights.rulesTitle")}</h3>
          </div>
          <p className="muted">{t("coverHighlights.rulesBody")}</p>
        </article>

        <article className="clay-card clay-card-interactive stack">
          <div className="row">
            <span className="badge badge-mint">
              <Icon name="document" size={16} /> SEC
            </span>
            <h3>{t("coverHighlights.provenanceTitle")}</h3>
          </div>
          <p className="muted">{t("coverHighlights.provenanceBody")}</p>
        </article>
      </div>

      <p role="note" className="muted small">
        {t("app.educationalNotice")}
      </p>
    </section>
  );
}
