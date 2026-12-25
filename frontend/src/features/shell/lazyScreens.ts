import { lazy } from "react";

// Every screen loads on demand: the initial bundle carries the shell
// only, and each screen arrives as its own chunk when first opened.
export const AssistantChatScreen = lazy(() =>
  import("../assistant/AssistantChatScreen").then((m) => ({
    default: m.AssistantChatScreen,
  })),
);
export const AuthWorkspace = lazy(() =>
  import("../auth/AuthWorkspace").then((m) => ({ default: m.AuthWorkspace })),
);
export const AuthSplitScreen = lazy(() =>
  import("../auth/AuthSplitScreen").then((m) => ({ default: m.AuthSplitScreen })),
);
export const CompaniesScreen = lazy(() =>
  import("../companies/CompaniesScreen").then((m) => ({ default: m.CompaniesScreen })),
);
export const CompanyReportScreen = lazy(() =>
  import("../company/CompanyReportScreen").then((m) => ({
    default: m.CompanyReportScreen,
  })),
);
export const LandingPage = lazy(() =>
  import("../landing/LandingPage").then((m) => ({ default: m.LandingPage })),
);
export const DocsScreen = lazy(() =>
  import("../docs/DocsScreen").then((m) => ({ default: m.DocsScreen })),
);
export const MarketScreen = lazy(() =>
  import("../market/MarketScreen").then((m) => ({ default: m.MarketScreen })),
);
export const PeersScreen = lazy(() =>
  import("../peers/PeersScreen").then((m) => ({ default: m.PeersScreen })),
);
export const AboutScreen = lazy(() =>
  import("../about/AboutScreen").then((m) => ({ default: m.AboutScreen })),
);
export const NotFoundPage = lazy(() =>
  import("../system/SystemPages").then((m) => ({ default: m.NotFoundPage })),
);
export const ErrorPage = lazy(() =>
  import("../system/SystemPages").then((m) => ({ default: m.ErrorPage })),
);
export const MaintenancePage = lazy(() =>
  import("../system/SystemPages").then((m) => ({ default: m.MaintenancePage })),
);
export const SavedScreen = lazy(() =>
  import("../saved/SavedScreen").then((m) => ({ default: m.SavedScreen })),
);
export const SearchScreen = lazy(() =>
  import("../search/SearchScreen").then((m) => ({ default: m.SearchScreen })),
);
export const AdminScreen = lazy(() =>
  import("../admin/AdminScreen").then((m) => ({ default: m.AdminScreen })),
);
export const OnboardingScreen = lazy(() =>
  import("../onboarding/OnboardingScreen").then((m) => ({
    default: m.OnboardingScreen,
  })),
);
export const SettingsScreen = lazy(() =>
  import("../settings/SettingsScreen").then((m) => ({ default: m.SettingsScreen })),
);
export const SourcesScreen = lazy(() =>
  import("../sources/SourcesScreen").then((m) => ({ default: m.SourcesScreen })),
);
export const LearnScreen = lazy(() =>
  import("../learn/LearnScreen").then((m) => ({ default: m.LearnScreen })),
);
export const WorkspaceScreen = lazy(() =>
  import("../workspace/WorkspaceScreen").then((m) => ({ default: m.WorkspaceScreen })),
);
export const LegalScreen = lazy(() =>
  import("../legal/LegalScreen").then((m) => ({ default: m.LegalScreen })),
);
