import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { CompanyChartSection } from "./CompanyChartSection";
import { CompanyDataQualitySection } from "./CompanyDataQualitySection";
import { CompanyEvidenceModal } from "./CompanyEvidenceModal";
import { CompanyEvidenceTab } from "./CompanyEvidenceTab";
import { CompanyFairValueSection } from "./CompanyFairValueSection";
import { CompanyFilingEventsSection } from "./CompanyFilingEventsSection";
import { CompanyFilingsTab } from "./CompanyFilingsTab";
import { CompanyFinancialsTab } from "./CompanyFinancialsTab";
import { CompanyFundamentalsSection } from "./CompanyFundamentalsSection";
import { CompanyHeader } from "./CompanyHeader";
import { CompanyKeyFigures } from "./CompanyKeyFigures";
import { CompanyPeersTab } from "./CompanyPeersTab";
import { CompanyReportSections } from "./CompanyReportSections";
import { CompanyRightRail } from "./CompanyRightRail";
import { CompanyRiskSection } from "./CompanyRiskSection";
import { CompanyScoresSection } from "./CompanyScoresSection";
import { CompanyTabs, type CompanyTab } from "./CompanyTabs";
import {
  comparedPeerMetricIds,
  filingReferences,
  latestMetricPerId,
  metricsByPeriodDesc,
} from "./companyMetrics";
import { useCompanyReport } from "./useCompanyReport";

/**
 * Company page (v6 §8.3): header, tabs (Overview / Financials / Peers /
 * Valuation / Ownership / Filings / Evidence) and a right rail. Every
 * figure comes from the real backend through getCompany / getPeers; a
 * figure the backend does not have renders "Not available" naming its
 * missing source, never a guessed number. The raw end-of-day close is
 * never displayed (free-provider terms): the header and key figure
 * show only the price-data labelling (getLatestPriceInfo: as-of date,
 * provider, currency, staleness) next to figures calculated from the
 * stored bars, with loading, error and no-data as three distinct
 * states. Day/52-week ranges, candlesticks, fair value and
 * Value/Quality/Growth scores (D69), 13F ownership, analyst counts
 * and insider filings have no connected source. The summary is the
 * deterministic line set built from the
 * fetched report (D79) — no /explain POST on mount. A plain-words
 * explanation is available only through an explicit button, labelled
 * with where the verified figures are sent.
 *
 * This screen only composes: data lives in useCompanyReport, metric
 * selection in companyMetrics, and each section/tab is its own
 * component beside this file.
 */
export function CompanyReportScreen({
  ticker,
  onOpenAssistant,
}: {
  ticker: string;
  onOpenAssistant: (ticker: string) => void;
}) {
  const { t } = useTranslation();
  const {
    detail,
    priceState,
    filingEventsState,
    explanation,
    explainState,
    peers,
    loading,
    loadError,
    saveError,
    evidenceModal,
    setEvidenceModal,
    handleExplain,
    handleRetry,
    handleSave,
    openFigureEvidence,
  } = useCompanyReport(ticker);
  const [tab, setTab] = useState<CompanyTab>("overview");
  const [showAllPeriods, setShowAllPeriods] = useState(false);

  if (loading && detail === null) {
    return (
      <div className="screen">
        <LoadingSkeleton lines={8} label={t("common.loading")} />
      </div>
    );
  }

  if (loadError !== null || detail === null) {
    return (
      <div className="screen">
        <ErrorState
          message={loadError?.message ?? t("apiErrors.not_available")}
          requestId={loadError?.requestId}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
          retryFocusKey="company"
        />
      </div>
    );
  }

  const computedMetrics = latestMetricPerId(
    detail.computedMetrics ?? [],
    comparedPeerMetricIds(peers),
  );
  const riskFindings = detail.riskFindings ?? [];
  const allMetrics = metricsByPeriodDesc(detail.computedMetrics ?? []);
  const latestAllMetrics = latestMetricPerId(allMetrics);
  const tableMetrics = showAllPeriods ? allMetrics : latestAllMetrics;
  const filingRefs = filingReferences(allMetrics, riskFindings);
  const togglePeriods = () => setShowAllPeriods((prev) => !prev);

  return (
    <div className="screen">
      <div className="stack">
        <CompanyHeader
          detail={detail}
          priceState={priceState}
          saveError={saveError}
          handleSave={handleSave}
          onOpenAssistant={onOpenAssistant}
        />

        <CompanyTabs tab={tab} setTab={setTab} />

        <div className="company-layout">
          <div
            className="stack"
            role="tabpanel"
            tabIndex={0}
            id={`company-panel-${tab}`}
            aria-labelledby={`company-tab-${tab}`}
          >
            {tab === "overview" ? (
              <>
                <CompanyKeyFigures detail={detail} priceState={priceState} />
                <CompanyChartSection detail={detail} peers={peers} handleRetry={handleRetry} />
                <CompanyFundamentalsSection
                  computedMetrics={computedMetrics}
                  openFigureEvidence={openFigureEvidence}
                />
                <CompanyRiskSection
                  riskFindings={riskFindings}
                  openFigureEvidence={openFigureEvidence}
                />
                <CompanyFilingEventsSection state={filingEventsState} />
                <CompanyDataQualitySection detail={detail} />
                <CompanyReportSections detail={detail} />
              </>
            ) : null}

            {tab === "financials" ? (
              <CompanyFinancialsTab
                allMetrics={allMetrics}
                latestAllMetrics={latestAllMetrics}
                tableMetrics={tableMetrics}
                showAllPeriods={showAllPeriods}
                onTogglePeriods={togglePeriods}
                openFigureEvidence={openFigureEvidence}
              />
            ) : null}

            {tab === "peers" ? <CompanyPeersTab detail={detail} peers={peers} /> : null}

            {tab === "valuation" ? (
              <>
                <CompanyFairValueSection detail={detail} />
                <CompanyScoresSection detail={detail} />
                <NotAvailableCard
                  heading={t("company.analystHeading")}
                  note={t("notAvailable.analysts")}
                />
              </>
            ) : null}

            {tab === "ownership" ? (
              <>
                <NotAvailableCard
                  heading={t("company.ownershipHeading")}
                  note={t("notAvailable.ownership")}
                />
                <NotAvailableCard
                  heading={t("company.insidersHeading")}
                  note={t("notAvailable.insiders")}
                />
              </>
            ) : null}

            {tab === "filings" ? (
              <CompanyFilingsTab filingRefs={filingRefs} handleRetry={handleRetry} />
            ) : null}

            {tab === "evidence" ? (
              <CompanyEvidenceTab
                allMetrics={allMetrics}
                latestAllMetrics={latestAllMetrics}
                tableMetrics={tableMetrics}
                riskFindings={riskFindings}
                showAllPeriods={showAllPeriods}
                onTogglePeriods={togglePeriods}
                openFigureEvidence={openFigureEvidence}
              />
            ) : null}
          </div>

          <CompanyRightRail
            detail={detail}
            explanation={explanation}
            explainState={explainState}
            handleExplain={handleExplain}
            handleRetry={handleRetry}
            onOpenAssistant={onOpenAssistant}
            setTab={setTab}
          />
        </div>
      </div>

      {evidenceModal ? (
        <CompanyEvidenceModal
          evidenceModal={evidenceModal}
          onClose={() => setEvidenceModal(null)}
        />
      ) : null}
    </div>
  );
}
