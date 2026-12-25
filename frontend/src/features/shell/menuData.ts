import type { NavSvgName } from "./NavSvg";
import type { View } from "./views";

export type NavGroupKey = "markets" | "research" | "tools" | "learn" | "account";

export interface MenuDestination {
  id: string;
  labelKey: string;
  view: View;
  surfaceSlug?: string;
}

export interface MenuCategory {
  id: string;
  labelKey: string;
  icon: NavSvgName;
  items: MenuDestination[];
}

export interface MenuGroupConfig {
  key: NavGroupKey;
  labelKey: string;
  categories: MenuCategory[];
  guide: {
    headlineKey: string;
    actionKey: string;
    view: View;
  };
}

export const PRIMARY_NAV_GROUPS: MenuGroupConfig[] = [
  {
    key: "markets",
    labelKey: "nav.marketsGroup",
    categories: [
      {
        id: "pk",
        labelKey: "nav.pakistanCol",
        icon: "globe",
        items: [
          {
            id: "psx-overview",
            labelKey: "nav.psxOverview",
            view: "workspace",
            surfaceSlug: "psx-overview",
          },
          {
            id: "market-indices",
            labelKey: "nav.marketIndices",
            view: "workspace",
            surfaceSlug: "indices",
          },
          {
            id: "sector-performance",
            labelKey: "nav.sectorPerformance",
            view: "workspace",
            surfaceSlug: "sector-analysis",
          },
          {
            id: "announcements",
            labelKey: "nav.announcements",
            view: "workspace",
            surfaceSlug: "news-announcements",
          },
        ],
      },
      {
        id: "us",
        labelKey: "nav.unitedStatesCol",
        icon: "building-2",
        items: [
          { id: "us-overview", labelKey: "nav.usOverview", view: "market" },
          { id: "company-filings", labelKey: "nav.companyFilings", view: "companies" },
          {
            id: "industry-groups",
            labelKey: "nav.industryGroups",
            view: "workspace",
            surfaceSlug: "sector-overview",
          },
          { id: "revenue-growth", labelKey: "nav.revenueGrowth", view: "peers" },
        ],
      },
      {
        id: "economy",
        labelKey: "nav.economyCol",
        icon: "landmark",
        items: [
          { id: "treasury-yields", labelKey: "nav.treasuryYields", view: "market" },
          {
            id: "inflation",
            labelKey: "nav.inflation",
            view: "workspace",
            surfaceSlug: "macro-dashboard",
          },
          {
            id: "economic-calendar",
            labelKey: "nav.economicCalendar",
            view: "workspace",
            surfaceSlug: "market-calendar",
          },
          {
            id: "exchange-rates",
            labelKey: "nav.exchangeRates",
            view: "workspace",
            surfaceSlug: "currency-exposure",
          },
        ],
      },
    ],
    guide: {
      headlineKey: "nav.guideMarketsHeadline",
      actionKey: "nav.guideMarketsAction",
      view: "sources",
    },
  },
  {
    key: "research",
    labelKey: "nav.researchGroup",
    categories: [
      {
        id: "companies",
        labelKey: "nav.companiesCol",
        icon: "building-2",
        items: [
          { id: "company-search", labelKey: "nav.companySearch", view: "search" },
          { id: "company-directory", labelKey: "nav.companies", view: "companies" },
          {
            id: "risk-factors",
            labelKey: "nav.riskFactors",
            view: "workspace",
            surfaceSlug: "research-summary",
          },
          {
            id: "valuation",
            labelKey: "nav.valuation",
            view: "workspace",
            surfaceSlug: "valuation",
          },
        ],
      },
      {
        id: "compare",
        labelKey: "nav.compareCol",
        icon: "scale",
        items: [
          { id: "compare-peers", labelKey: "nav.comparePeers", view: "peers" },
          {
            id: "saved-comparisons",
            labelKey: "nav.industryPeers",
            view: "workspace",
            surfaceSlug: "saved-comparisons",
          },
          {
            id: "growth-rates",
            labelKey: "nav.growthRates",
            view: "workspace",
            surfaceSlug: "historical-snapshots",
          },
        ],
      },
      {
        id: "evidence",
        labelKey: "nav.evidenceCol",
        icon: "file-text",
        items: [
          {
            id: "filing-library",
            labelKey: "nav.filingLibrary",
            view: "workspace",
            surfaceSlug: "document-viewer",
          },
          { id: "data-sources", labelKey: "nav.dataSources", view: "sources" },
          { id: "calculations", labelKey: "nav.calculations", view: "docs" },
        ],
      },
    ],
    guide: {
      headlineKey: "nav.guideResearchHeadline",
      actionKey: "nav.guideResearchAction",
      view: "companies",
    },
  },
  {
    key: "tools",
    labelKey: "nav.toolsGroup",
    categories: [
      {
        id: "discover",
        labelKey: "nav.discoverCol",
        icon: "sliders-horizontal",
        items: [
          {
            id: "stock-screener",
            labelKey: "nav.stockScreener",
            view: "workspace",
            surfaceSlug: "screener",
          },
          {
            id: "sector-map",
            labelKey: "nav.sectorMap",
            view: "workspace",
            surfaceSlug: "market-heatmap",
          },
          {
            id: "saved-filters",
            labelKey: "nav.savedFilters",
            view: "workspace",
            surfaceSlug: "saved-screens",
          },
          { id: "all-tools", labelKey: "nav.workspace", view: "workspace" },
        ],
      },
      {
        id: "workspace",
        labelKey: "nav.workspaceCol",
        icon: "layers",
        items: [
          { id: "saved-work", labelKey: "nav.savedResearch", view: "saved" },
          {
            id: "watchlist-tool",
            labelKey: "nav.watchlist",
            view: "workspace",
            surfaceSlug: "dashboard",
          },
          { id: "notes", labelKey: "nav.notes", view: "workspace", surfaceSlug: "notes" },
          {
            id: "downloads",
            labelKey: "nav.downloads",
            view: "workspace",
            surfaceSlug: "reports",
          },
        ],
      },
      {
        id: "assistant",
        labelKey: "nav.assistantCol",
        icon: "activity",
        items: [
          { id: "ask-question", labelKey: "nav.askQuestion", view: "assistant" },
          {
            id: "doc-chat",
            labelKey: "nav.checkAnswer",
            view: "workspace",
            surfaceSlug: "document-chat",
          },
          { id: "reading-filing", labelKey: "nav.readingFiling", view: "learn" },
        ],
      },
    ],
    guide: {
      headlineKey: "nav.guideToolsHeadline",
      actionKey: "nav.guideToolsAction",
      view: "workspace",
    },
  },
  {
    key: "learn",
    labelKey: "nav.learnGroup",
    categories: [
      {
        id: "essentials",
        labelKey: "nav.essentialsCol",
        icon: "book-open",
        items: [
          { id: "learn-path", labelKey: "nav.learn", view: "learn" },
          { id: "how-it-works", labelKey: "nav.howItWorks", view: "docs" },
          { id: "about", labelKey: "nav.about", view: "about" },
        ],
      },
      {
        id: "reference",
        labelKey: "nav.referenceCol",
        icon: "file-text",
        items: [
          { id: "data-sources-ref", labelKey: "nav.dataSources", view: "sources" },
          { id: "methodology", labelKey: "nav.methodology", view: "docs" },
          {
            id: "help-centre",
            labelKey: "nav.helpCentre",
            view: "workspace",
            surfaceSlug: "contact-support",
          },
        ],
      },
    ],
    guide: {
      headlineKey: "nav.guideLearnHeadline",
      actionKey: "nav.guideLearnAction",
      view: "learn",
    },
  },
];

export const ACCOUNT_NAV_GROUP: MenuGroupConfig = {
  key: "account",
  labelKey: "nav.account",
  categories: [
    {
      id: "profile",
      labelKey: "nav.profileCol",
      icon: "user",
      items: [
        { id: "acc-settings", labelKey: "nav.profile", view: "settings" },
        { id: "acc-saved", labelKey: "nav.saved", view: "saved" },
        { id: "acc-assistant", labelKey: "nav.assistant", view: "assistant" },
      ],
    },
    {
      id: "preferences",
      labelKey: "nav.preferencesCol",
      icon: "sliders-horizontal",
      items: [
        { id: "pref-appearance", labelKey: "nav.settings", view: "settings" },
        { id: "pref-onboarding", labelKey: "nav.onboarding", view: "onboarding" },
      ],
    },
    {
      id: "security",
      labelKey: "nav.securityCol",
      icon: "lock",
      items: [
        { id: "sec-privacy", labelKey: "nav.privacy", view: "legal-privacy" },
        { id: "sec-terms", labelKey: "nav.terms", view: "legal-terms" },
      ],
    },
  ],
  guide: {
    headlineKey: "nav.guideTitle",
    actionKey: "nav.guideAction",
    view: "docs",
  },
};
