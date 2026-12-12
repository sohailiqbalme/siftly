import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getSources } from "../../api/client";
import type { SourceInfo } from "../../api/types";
import { ErrorState, EmptyState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Data sources: one card per source from getSources(), plus the card of
 * things Siftly never does. SEC EDGAR, the free end-of-day price
 * providers (Twelve Data / Massive, chosen in configuration), macro
 * (BLS / BEA / Treasury), the free explanation providers (Gemini /
 * Groq, with the free-tier disclosure) and voice (Groq Whisper plus
 * browser read-aloud, with the audio disclosure) are connected; each
 * card states the configuration it still needs and what shows until
 * then. 13F, Form 4 and headline tone stay planned (D67, D81). All
 * card copy lives in i18n (sources.cards.*), so this screen holds no
 * source wording of its own.
 */
export function SourcesScreen() {
  const { t, i18n } = useTranslation();
  const [sources, setSources] = useState<SourceInfo[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const neverList = t("sources.neverList", { returnObjects: true }) as unknown as string[];

  const handleRetry = () => {
    setLoading(true);
    setError(null);
    setAttempt((count) => count + 1);
  };

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await getSources();
        if (active) {
          setSources(loaded);
        }
      } catch (err) {
        if (active && err instanceof ApiError) {
          setError(err);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [attempt]);

  return (
    <section className="screen" aria-label={t("sources.heading")}>
      <div className="page-head">
        <h2 className="screen-heading">{t("sources.heading")}</h2>
        <p className="muted">{t("sources.subheading")}</p>
      </div>
      {loading ? (
        <LoadingSkeleton lines={5} label={t("common.loading")} />
      ) : error ? (
        <ErrorState
          message={error.displayMessage((key: string) => t(key), i18n.language)}
          requestId={error.requestId}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
        />
      ) : sources !== null && sources.length === 0 ? (
        <EmptyState message={t("sources.empty")} />
      ) : (
        <div className="stack">
          <div className="card-grid-wide">
            {(sources ?? []).map((source) => (
              <article key={source.name} className="clay-card clay-card-interactive stack">
                <div className="row-between">
                  <h3>{source.name}</h3>
                  <span
                    className={`badge ${source.status === "live" ? "badge-mint" : "badge-amber"}`}
                  >
                    <span
                      className={source.status === "live" ? "status-dot" : "status-dot-delayed"}
                      aria-hidden="true"
                    />
                    {source.status === "live" ? t("sources.live") : t("sources.planned")}
                  </span>
                </div>
                <p>{source.provides}</p>
                <p className="muted small">{source.freshness}</p>
                <p>{source.does}</p>
                <p className="small muted">{source.neverDoes}</p>
              </article>
            ))}
          </div>
          <article className="panel stack">
            <h3>{t("sources.adapterHeading")}</h3>
            <p>{t("sources.adapterBody")}</p>
            <p className="muted">{t("sources.adapterCurrency")}</p>
          </article>
          <article className="glass-panel stack">
            <h3>{t("sources.neverHeading")}</h3>
            <ul className="stack">
              {neverList.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </article>
        </div>
      )}
    </section>
  );
}
