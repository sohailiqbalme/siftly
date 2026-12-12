import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import type { CompanyDetail, Figure } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { FigureGuide } from "../../components/FigureGuide";
import { formatFigure } from "../../components/formatNumber";
import type { PriceState } from "./useCompanyReport";

function KeyFigure({
  label,
  figure,
  format,
  display,
  meaning,
  read,
}: {
  label: string;
  figure: Figure;
  format: (value: number) => string;
  meaning?: string;
  read?: string;
  /** Verbatim display text (e.g. price-data as-of labelling — never a
   * raw price); wins over the numeric format when present. */
  display?: string;
}) {
  const { t } = useTranslation();
  return (
    <div className="field">
      <span>{label}</span>
      {display !== undefined ? (
        <span className="number mono">{display}</span>
      ) : figure.value === null ? (
        <span className="muted">{t("analysis.notAvailable")}</span>
      ) : (
        <span className="number">{format(figure.value)}</span>
      )}
      <EvidenceChip source={figure.source} filedDate={figure.filedDate} figureName={label} />
      <FigureGuide meaning={meaning} read={read} />
    </div>
  );
}

/**
 * Key figures row: the price-data as-of labelling (never a raw
 * price), market cap, P/E and EPS growth, each with provenance and a
 * plain meaning / how-to-read guide.
 */
export function CompanyKeyFigures({
  detail,
  priceState,
}: {
  detail: CompanyDetail;
  priceState: PriceState;
}) {
  const { t, i18n } = useTranslation();
  const keyFigures: {
    label: string;
    figure: Figure;
    format: (value: number) => string;
    display?: string;
    meaning: string;
    read: string;
  }[] = [
    {
      // No raw price is ever shown: the key figure carries the
      // price-data as-of labelling; calculated price figures (P/E and
      // friends) live in the computed-metrics list with evidence.
      label: t("company.priceLabel"),
      figure:
        priceState.kind === "loaded" && priceState.info !== null
          ? {
              value: null,
              source: priceState.info.provider || detail.price.source,
              filedDate: null,
            }
          : detail.price,
      format: (value) => formatFigure(value, "currency", { language: i18n.language }),
      meaning: t("figures.key.price.meaning"),
      read: t("figures.key.price.read"),
      display:
        priceState.kind === "loading"
          ? t("company.priceLoading")
          : priceState.kind === "error"
            ? t("company.priceError")
            : priceState.info !== null && priceState.info.asOfDate !== ""
              ? t("company.priceDataAsOf", {
                  date: formatIsoDate(priceState.info.asOfDate, i18n.language),
                })
              : priceState.info !== null
                ? t("company.priceDelayedNote")
                : undefined,
    },
    {
      label: t("company.marketCapLabel"),
      figure: detail.marketCap,
      // No currency rides on this figure, so none is assumed.
      format: (value) => formatFigure(value, "currency", { language: i18n.language }),
      meaning: t("figures.key.marketCap.meaning"),
      read: t("figures.key.marketCap.read"),
    },
    {
      label: t("figures.metrics.priceToEarnings.name"),
      figure: detail.pe,
      format: (value) => formatFigure(value, "multiple"),
      meaning: t("figures.metrics.priceToEarnings.meaning"),
      read: t("figures.metrics.priceToEarnings.read"),
    },
    {
      label: t("company.epsGrowthLabel"),
      figure: detail.epsGrowth1y,
      format: (value) => formatFigure(value, "signedPercent"),
      meaning: t("figures.key.epsGrowth.meaning"),
      read: t("figures.key.epsGrowth.read"),
    },
  ];
  return (
    <section className="panel">
      <h2>{t("company.keyFiguresHeading")}</h2>
      <div className="card-grid">
        {keyFigures.map((figure) => (
          <KeyFigure
            key={figure.label}
            label={figure.label}
            figure={figure.figure}
            format={figure.format}
            display={figure.display}
            meaning={figure.meaning}
            read={figure.read}
          />
        ))}
      </div>
    </section>
  );
}
