import { useTranslation } from "react-i18next";
import type { CompanyDetail, Figure } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { FigureGuide } from "../../components/FigureGuide";
import { formatNumber } from "../../components/formatNumber";

function ScoreFigure({ label, figure }: { label: string; figure: Figure }) {
  const { t } = useTranslation();
  return (
    <div className="field">
      <span>{label}</span>
      {figure.value === null ? (
        <span className="muted">{t("notAvailable.scores")}</span>
      ) : (
        <>
          <span className="number">{formatNumber(figure.value, 1)}</span>
          <EvidenceChip source={figure.source} filedDate={figure.filedDate} figureName={label} />
        </>
      )}
      <FigureGuide meaning={t("figures.key.scores.meaning")} read={t("figures.key.scores.read")} />
    </div>
  );
}

/** Value / Quality / Growth scores (D69): "Not available" naming the
 * missing source until a connected source provides them. */
export function CompanyScoresSection({ detail }: { detail: CompanyDetail }) {
  const { t } = useTranslation();
  const scoreAreas: { label: string; figure: Figure }[] = [
    { label: t("analysis.value"), figure: detail.scores.value },
    { label: t("company.qualityLabel"), figure: detail.scores.quality },
    { label: t("company.growthLabel"), figure: detail.scores.growth },
  ];
  return (
    <section className="panel" aria-label={t("company.scoresHeading")}>
      <h2>{t("company.scoresHeading")}</h2>
      <p className="muted">{t("company.scoresNote")}</p>
      <div className="stack">
        {scoreAreas.map((score) => (
          <ScoreFigure key={score.label} label={score.label} figure={score.figure} />
        ))}
      </div>
    </section>
  );
}
