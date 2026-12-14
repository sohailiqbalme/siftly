import { useRef, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection } from "@siftly/i18n";

export type CompanyTab =
  "overview" | "financials" | "peers" | "valuation" | "ownership" | "filings" | "evidence";

/** The company report tab list (Overview / Financials / Peers /
 * Valuation / Ownership / Filings / Evidence). Roving tabindex: only
 * the selected tab is in the Tab order; ArrowLeft/ArrowRight (swapped
 * in RTL), Home and End move and select. Only the selected tab names
 * a panel with aria-controls, because only that panel is rendered. */
export function CompanyTabs({
  tab,
  setTab,
}: {
  tab: CompanyTab;
  setTab: (tab: CompanyTab) => void;
}) {
  const { t, i18n } = useTranslation();
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const tabs: { id: CompanyTab; label: string }[] = [
    { id: "overview", label: t("company.tabOverview") },
    { id: "financials", label: t("company.tabFinancials") },
    { id: "peers", label: t("company.tabPeers") },
    { id: "valuation", label: t("company.tabValuation") },
    { id: "ownership", label: t("company.tabOwnership") },
    { id: "filings", label: t("company.tabFilings") },
    { id: "evidence", label: t("company.tabEvidence") },
  ];

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const isRtl = getTextDirection(i18n.language) === "rtl";
    const forwardKey = isRtl ? "ArrowLeft" : "ArrowRight";
    const backKey = isRtl ? "ArrowRight" : "ArrowLeft";
    let nextIndex: number | null = null;
    if (event.key === forwardKey) {
      nextIndex = (index + 1) % tabs.length;
    } else if (event.key === backKey) {
      nextIndex = (index - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = tabs.length - 1;
    }
    if (nextIndex === null) return;
    event.preventDefault();
    setTab(tabs[nextIndex].id);
    tabRefs.current[nextIndex]?.focus();
  };

  return (
    <div className="tabs" role="tablist" aria-label={t("company.tabsLabel")}>
      {tabs.map((item, index) => (
        <button
          key={item.id}
          ref={(element) => {
            tabRefs.current[index] = element;
          }}
          type="button"
          role="tab"
          id={`company-tab-${item.id}`}
          aria-selected={tab === item.id}
          aria-controls={tab === item.id ? `company-panel-${item.id}` : undefined}
          tabIndex={tab === item.id ? 0 : -1}
          className="tab"
          onClick={() => setTab(item.id)}
          onKeyDown={(event) => onKeyDown(event, index)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
