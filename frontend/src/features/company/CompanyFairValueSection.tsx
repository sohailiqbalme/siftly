import { useTranslation } from "react-i18next";
import type { CompanyDetail } from "../../api/types";
import { FigureGuide } from "../../components/FigureGuide";
import { formatFigure } from "../../components/formatNumber";
import { plainDisplayText } from "../../components/plainText";

/** Fair value panel (D69): "Not available" until the backend
 * provides a fair value; the cautious/base/optimistic layout is
 * ready for that day. */
export function CompanyFairValueSection({ detail }: { detail: CompanyDetail }) {
  const { t, i18n } = useTranslation();
  return (
    <section className="panel" aria-label={t("company.fairValueHeading")}>
      <h2>{t("company.fairValueHeading")}</h2>
      <p className="muted">{t("company.fairValueNote")}</p>
      {detail.fairValue === null ? (
        <>
          <p role="status" className="muted">
            {t("notAvailable.fairValue")}
          </p>
        </>
      ) : (
        // Future UI pending D69: renders when the backend provides a
        // fair value. mapReportToDetail sets fairValue: null today.
        <>
          <div className="card-grid">
            <div className="field">
              <span>{t("company.fairValueCautious")}</span>
              <span className="number">
                {formatFigure(detail.fairValue.cautious, "currency", { language: i18n.language })}
              </span>
            </div>
            <div className="field">
              <span>{t("company.fairValueBase")}</span>
              <span className="number">
                {formatFigure(detail.fairValue.base, "currency", { language: i18n.language })}
              </span>
            </div>
            <div className="field">
              <span>{t("company.fairValueOptimistic")}</span>
              <span className="number">
                {formatFigure(detail.fairValue.optimistic, "currency", { language: i18n.language })}
              </span>
            </div>
          </div>
          <FigureGuide
            meaning={t("figures.key.fairValue.meaning")}
            read={t("figures.key.fairValue.read")}
          />
          <h3>{t("company.fairValueAssumptions")}</h3>
          <div className="stack">
            {detail.fairValue.assumptions.map((assumption) => (
              <p key={assumption}>{plainDisplayText(assumption)}</p>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
