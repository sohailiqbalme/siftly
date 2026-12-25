import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getHealth, getSources } from "../../api/client";
import type { SourceInfo } from "../../api/types";
import { ErrorState, EmptyState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Data sources: one card per source from getSources(), plus the card of
 * things Siftly never does. Status is honest: a source reads Live only
 * when the backend health/config payload says it is configured (SEC
 * EDGAR needs no key); key-dependent sources — free end-of-day prices
 * (Twelve Data / Massive), explanations (Gemini / Groq) and voice
 * (Groq Whisper / browser speech) — read "Built — key needed" until
 * configured, and macro reads "Partially live" while only the BEA
 * key is missing (Treasury/BLS are keyless). 13F, Form 4 and headline
 * tone stay planned (D67, D81). All card copy lives in i18n
 * (sources.cards.*), so this screen holds no source wording of its own.
 */
export function SourcesScreen() {
  const { t, i18n } = useTranslation();
  const [sources, setSources] = useState<SourceInfo[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [health, setHealth] = useState<"checking" | "ok" | "down">("checking");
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
        if (active) {
          // A failure is never presented as an empty source list.
          setError(
            err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
          );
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

  // Reachability only (ADM-06/DEV-01 inspection): never edits a
  // provider setting and never claims data was refreshed.
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    void getHealth(controller.signal).then(
      () => {
        if (active) setHealth("ok");
      },
      () => {
        if (active) setHealth("down");
      },
    );
    return () => {
      active = false;
      controller.abort();
    };
  }, [attempt]);

  return (
    <section className="screen" aria-label={t("sources.heading")}>
      <div className="page-head">
        <h1 className="screen-heading" tabIndex={-1} data-retry-focus="sources">
          {t("sources.heading")}
        </h1>
        <p className="muted">{t("sources.subheading")}</p>
      </div>
      <article className="panel stack" aria-label={t("sources.healthHeading")}>
        <h2>{t("sources.healthHeading")}</h2>
        <p role="status">
          {health === "checking"
            ? t("sources.healthChecking")
            : health === "ok"
              ? t("sources.healthOk")
              : t("sources.healthDown")}
        </p>
      </article>
      {loading ? (
        <LoadingSkeleton lines={5} label={t("common.loading")} />
      ) : error ? (
        <ErrorState
          message={error.displayMessage((key: string) => t(key), i18n.language)}
          requestId={error.requestId}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
          retryFocusKey="sources"
          error={error}
          waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
          retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
        />
      ) : sources !== null && sources.length === 0 ? (
        <EmptyState
          message={t("sources.empty")}
          actionLabel={t("common.retry")}
          onAction={handleRetry}
        />
      ) : (
        <div className="stack">
          <div className="card-grid-wide">
            {(sources ?? []).map((source) => (
              <article key={source.id} className="clay-card clay-card-interactive stack">
                <div className="row-between">
                  <h2>{source.name}</h2>
                  <span
                    className={`badge ${source.status === "live" ? "badge-mint" : "badge-amber"}`}
                  >
                    <span
                      className={source.status === "live" ? "status-dot" : "status-dot-delayed"}
                      aria-hidden="true"
                    />
                    {source.status === "live"
                      ? t("sources.live")
                      : source.status === "partial"
                        ? t("sources.partial")
                        : source.status === "builtKeyNeeded"
                          ? t("sources.builtKeyNeeded")
                          : t("sources.planned")}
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
            <h2>{t("sources.adapterHeading")}</h2>
            <p>{t("sources.adapterBody")}</p>
            <p className="muted">{t("sources.adapterCurrency")}</p>
          </article>
          <article className="glass-panel stack">
            <h2>{t("sources.neverHeading")}</h2>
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
