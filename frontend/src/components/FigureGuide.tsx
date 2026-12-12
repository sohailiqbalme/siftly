import { useTranslation } from "react-i18next";
import { metricSlug } from "./metricGuide";

/**
 * Plain name / meaning / how-to-read for one figure, from the
 * figures.* i18n guide (EN + UR). Used wherever a figure is shown so
 * a non-expert always sees what the number means and how to read a
 * higher or lower value — description only, never a verdict.
 */

export function useMetricGuide(metricId: string): {
  name: string | null;
  meaning: string | null;
  read: string | null;
} {
  const { t } = useTranslation();
  const slug = metricSlug(metricId);
  if (slug === null) return { name: null, meaning: null, read: null };
  return {
    name: t(`figures.metrics.${slug}.name`),
    meaning: t(`figures.metrics.${slug}.meaning`),
    read: t(`figures.metrics.${slug}.read`),
  };
}

/** Meaning + how-to-read lines under a figure. Renders nothing when
 * neither line is known (unknown metric: name/value still show). */
export function FigureGuide({
  meaning,
  read,
}: {
  meaning?: string | null;
  read?: string | null;
}) {
  const { t } = useTranslation();
  if (!meaning && !read) return null;
  return (
    <div className="stack">
      {meaning ? <p className="small muted">{meaning}</p> : null}
      {read ? (
        <p className="small muted">
          <strong>{t("figures.howToRead")}:</strong> {read}
        </p>
      ) : null}
    </div>
  );
}

/** Guide lines for a registered metric id. */
export function MetricGuide({ metricId }: { metricId: string }) {
  const guide = useMetricGuide(metricId);
  return <FigureGuide meaning={guide.meaning} read={guide.read} />;
}
