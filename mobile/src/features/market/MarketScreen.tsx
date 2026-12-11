import { View } from "react-native";
import { useTranslation } from "react-i18next";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { ScreenTitle } from "../../components/ScreenTitle";

/**
 * Market (v6 brief section 9, mirroring web section 8.1): the same eight
 * sections in the same order. No market backend exists yet, so every
 * section fails closed with its Not-available note naming the missing
 * source — licensed index/sector feed (decision B2), BLS / BEA / Treasury
 * macro adapter not built. No figure is invented here.
 */
export function MarketScreen() {
  const { t } = useTranslation();
  const sections = [
    { heading: t("market.indexHeading"), note: t("notAvailable.indexCards") },
    { heading: t("market.sectorMovesHeading"), note: t("notAvailable.sectorMoves") },
    { heading: t("market.breadthHeading"), note: t("notAvailable.breadth") },
    { heading: t("market.riskMeterHeading"), note: t("notAvailable.riskMeter") },
    { heading: t("market.fredHeading"), note: t("notAvailable.fred") },
    { heading: t("market.earningsHeading"), note: t("notAvailable.earnings") },
    { heading: t("market.deskWireHeading"), note: t("notAvailable.deskWire") },
    { heading: t("market.watchlistHeading"), note: t("notAvailable.watchlist") },
  ];
  return (
    <View accessibilityLabel={t("nav.market")}>
      <ScreenTitle title={t("market.heading")} subtitle={t("market.subheading")} />
      {sections.map((section) => (
        <NotAvailableCard key={section.heading} heading={section.heading} note={section.note} />
      ))}
    </View>
  );
}
