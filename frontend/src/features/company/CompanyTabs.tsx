import { useTranslation } from "react-i18next";

export type CompanyTab =
  "overview" | "financials" | "peers" | "valuation" | "ownership" | "filings" | "evidence";

/** The company report tab list (Overview / Financials / Peers /
 * Valuation / Ownership / Filings / Evidence). */
export function CompanyTabs({
  tab,
  setTab,
}: {
  tab: CompanyTab;
  setTab: (tab: CompanyTab) => void;
}) {
  const { t } = useTranslation();
  const tabs: { id: CompanyTab; label: string }[] = [
    { id: "overview", label: t("company.tabOverview") },
    { id: "financials", label: t("company.tabFinancials") },
    { id: "peers", label: t("company.tabPeers") },
    { id: "valuation", label: t("company.tabValuation") },
    { id: "ownership", label: t("company.tabOwnership") },
    { id: "filings", label: t("company.tabFilings") },
    { id: "evidence", label: t("company.tabEvidence") },
  ];
  return (
    <div className="tabs" role="tablist" aria-label={t("company.tabsLabel")}>
      {tabs.map((item) => (
        <button
          key={item.id}
          type="button"
          role="tab"
          id={`company-tab-${item.id}`}
          aria-selected={tab === item.id}
          aria-controls={`company-panel-${item.id}`}
          className="tab"
          onClick={() => setTab(item.id)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
