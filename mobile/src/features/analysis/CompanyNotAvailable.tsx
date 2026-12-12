import { View } from "react-native";
import { useTranslation } from "react-i18next";
import { NotAvailableCard } from "../../components/NotAvailableCard";

/**
 * Company sections with no real source yet, matching the web company
 * page list: price labelling/ranges and chart (free end-of-day
 * price data, raw close never displayed),
 * Value/Quality/Growth scores and fair value (decision D69), analyst
 * ratings, 13F ownership and Form 4 insiders (no source connected).
 * Each card names its missing source; nothing is estimated.
 */
export function CompanyNotAvailable() {
  const { t } = useTranslation();
  const sections = [
    { heading: t("company.priceLabel"), note: t("notAvailable.price") },
    {
      heading: `${t("company.rangeDay")} · ${t("company.range52Week")}`,
      note: t("company.rangeNote"),
    },
    { heading: t("company.scoresHeading"), note: t("notAvailable.scores") },
    { heading: t("company.fairValueHeading"), note: t("notAvailable.fairValue") },
    { heading: t("company.analystHeading"), note: t("notAvailable.analysts") },
    { heading: t("company.ownershipHeading"), note: t("notAvailable.ownership") },
    { heading: t("company.insidersHeading"), note: t("notAvailable.insiders") },
  ];
  return (
    <View>
      {sections.map((section) => (
        <NotAvailableCard key={section.heading} heading={section.heading} note={section.note} />
      ))}
    </View>
  );
}
