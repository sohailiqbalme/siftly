import { useState } from "react";
import { useTranslation } from "react-i18next";
import { downloadEvidenceBundle } from "../../api/client";
import { formatIsoDate } from "@siftly/shared";
import type { CompanyDetail } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import type { PriceState } from "./useCompanyReport";

/**
 * Company header card: sector, ticker, name, the price-data labelling
 * (as-of date, provider, currency, staleness — never a raw price),
 * unavailable day/52-week ranges, and the save / export / assistant
 * actions.
 */
export function CompanyHeader({
  detail,
  priceState,
  saveError,
  handleSave,
  onOpenAssistant,
}: {
  detail: CompanyDetail;
  priceState: PriceState;
  saveError: string | null;
  handleSave: () => void;
  onOpenAssistant: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [exportError, setExportError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<"json" | "csv" | "pdf" | "xlsx" | null>(null);
  const [exportDone, setExportDone] = useState(false);
  const handleExportBundle = (format: "json" | "csv" | "pdf" | "xlsx") => {
    if (!detail.companyId || !detail.reportId || exporting !== null) return;
    setExportError(null);
    setExportDone(false);
    setExporting(format);
    downloadEvidenceBundle(detail.companyId, detail.reportId, format)
      .then(() => setExportDone(true))
      .catch(() => {
        setExportError(t("company.exportBundleError"));
      })
      .finally(() => setExporting(null));
  };
  return (
    <div className="clay-card stack">
      <div className="row-between">
        <div className="stack">
          <div className="row">
            <span className="badge badge-indigo">{detail.sector}</span>
            {detail.dataQuality?.provenanceComplete ? (
              <span className="badge badge-mint">{t("analysis.dataQualityHeading")}</span>
            ) : null}
          </div>
          <h1 className="screen-heading" tabIndex={-1} data-retry-focus="company">
            <span className="ticker number">{detail.ticker}</span>
          </h1>
          <p>{detail.name}</p>
          {priceState.kind === "loading" ? (
            <p role="status" className="muted">
              {t("company.priceLoading")}
            </p>
          ) : priceState.kind === "error" ? (
            <p role="alert" className="muted">
              {t("company.priceError")}{" "}
              <EvidenceChip
                source={detail.price.source}
                filedDate={detail.price.filedDate}
                figureName={t("company.priceLabel")}
              />
            </p>
          ) : priceState.info === null ? (
            <p role="status" className="muted">
              {t("company.priceNote")}{" "}
              <EvidenceChip
                source={detail.price.source}
                filedDate={detail.price.filedDate}
                figureName={t("company.priceLabel")}
              />
            </p>
          ) : (
            <p role="status" className="muted">
              {priceState.info.asOfDate !== "" && priceState.info.provider !== "" ? (
                <bdi>
                  {t("company.priceAsOf", {
                    date: formatIsoDate(priceState.info.asOfDate, i18n.language),
                    provider: priceState.info.provider,
                    currency: priceState.info.currency,
                  })}
                </bdi>
              ) : (
                t("company.priceDelayedNote")
              )}{" "}
              {priceState.info.stale ? <span>{t("company.priceStale")} </span> : null}
              <EvidenceChip
                source={
                  priceState.info.provider
                    ? `${priceState.info.provider} · ${formatIsoDate(priceState.info.asOfDate, i18n.language)}`
                    : detail.price.source
                }
                filedDate={null}
                figureName={t("company.priceLabel")}
              />
            </p>
          )}
          <p className="muted small">
            {t("company.rangeDay")}: {t("analysis.notAvailable")} · {t("company.range52Week")}:{" "}
            {t("analysis.notAvailable")} — {t("company.rangeNote")}
          </p>
        </div>
        <div className="row">
          <button type="button" className="btn-accent" onClick={handleSave}>
            {t("company.saveAnalysis")}
          </button>
          <button type="button" className="pill" onClick={() => window.print()}>
            {t("company.exportPdf")}
          </button>
          {detail.companyId && detail.reportId ? (
            <>
              <button
                type="button"
                className="pill"
                disabled={exporting !== null}
                onClick={() => handleExportBundle("json")}
              >
                {exporting === "json" ? t("company.exporting") : t("company.exportBundleJson")}
              </button>
              <button
                type="button"
                className="pill"
                disabled={exporting !== null}
                onClick={() => handleExportBundle("csv")}
              >
                {exporting === "csv" ? t("company.exporting") : t("company.exportBundleCsv")}
              </button>
              <button
                type="button"
                className="pill"
                disabled={exporting !== null}
                onClick={() => handleExportBundle("pdf")}
              >
                {exporting === "pdf" ? t("company.exporting") : t("company.exportBundlePdf")}
              </button>
              <button
                type="button"
                className="pill"
                disabled={exporting !== null}
                onClick={() => handleExportBundle("xlsx")}
              >
                {exporting === "xlsx" ? t("company.exporting") : t("company.exportBundleXlsx")}
              </button>
            </>
          ) : null}
          <button type="button" className="pill" onClick={() => onOpenAssistant(detail.ticker)}>
            {t("assistant.heading")}
          </button>
        </div>
      </div>
      {saveError !== null ? (
        <p role="status" className="muted">
          {saveError}
        </p>
      ) : null}
      {exportDone ? (
        <p role="status" className="muted">
          {t("company.exportBundleDone")}
        </p>
      ) : null}
      {exportError !== null ? (
        <p role="alert" className="muted">
          {exportError}
        </p>
      ) : null}
    </div>
  );
}
