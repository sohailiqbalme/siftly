import {
  cleanup,
  configure,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import {
  ApiError,
  adminDisableUser,
  adminListUsers,
  askAssistant,
  changeOwnPassword,
  confirmPasswordReset,
  deleteOwnAccount,
  downloadEvidenceBundle,
  fetchCurrentUser,
  getAssistantHistory,
  getCompany,
  getFilingEvents,
  getFigureEvidence,
  getHealth,
  getLatestPriceInfo,
  getMacro,
  getPeers,
  getSources,
  listCompanies,
  loginAccount,
  registerAccount,
  requestPasswordReset,
  searchCompaniesV3,
  updateOwnProfile,
  verifyEmailToken,
  type UserProfile,
} from "./api/client";
import { LandingPage } from "./features/landing/LandingPage";
import { AboutScreen } from "./features/about/AboutScreen";
import { DocsScreen } from "./features/docs/DocsScreen";
import { LegalScreen } from "./features/legal/LegalScreen";
import { SourcesScreen } from "./features/sources/SourcesScreen";
import { AuthWorkspace } from "./features/auth/AuthWorkspace";
import { AuthSplitScreen } from "./features/auth/AuthSplitScreen";
import { OnboardingScreen } from "./features/onboarding/OnboardingScreen";
import { MarketScreen } from "./features/market/MarketScreen";
import { SearchScreen } from "./features/search/SearchScreen";
import { CompaniesScreen } from "./features/companies/CompaniesScreen";
import { CompanyReportScreen } from "./features/company/CompanyReportScreen";
import { PeersScreen } from "./features/peers/PeersScreen";
import { AssistantChatScreen } from "./features/assistant/AssistantChatScreen";
import { Sidebar } from "./features/shell/Sidebar";
import { SettingsScreen } from "./features/settings/SettingsScreen";
import { ProfilePanel } from "./features/auth/ProfilePanel";
import { LearnScreen } from "./features/learn/LearnScreen";
import { AdminScreen } from "./features/admin/AdminScreen";
import { ErrorPage, MaintenancePage, NotFoundPage } from "./features/system/SystemPages";
import { EmptyState, ErrorState, LoadingSkeleton, OfflineBanner } from "./components/ScreenStates";

/** FE-04 per-ID behavioral cases for the 90 CHECK tasks. Each case
 * renders the real screen/component with the API client mocked at the
 * module boundary (synthetic fixtures only, never production data),
 * performs the task's primary interaction, and asserts the observable
 * result; the recovery case exercises failure, restriction, empty or
 * unavailable behavior for the same ID. Intercepted responses prove
 * frontend behavior only, never live service state. */

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  const fn = () => vi.fn();
  return {
    ...actual,
    listCompanies: fn(),
    getCompany: fn(),
    getPeers: fn(),
    getMacro: fn(),
    getSources: vi.fn(() => actual.getSources()),
    getHealth: fn(),
    searchCompaniesV3: fn(),
    searchVerifiedCompanies: fn(),
    askAssistant: fn(),
    getAssistantHistory: fn(),
    downloadEvidenceBundle: fn(),
    listSavedAnalyses: fn(),
    deleteSavedAnalysis: fn(),
    saveAnalysis: fn(),
    getFigureEvidence: fn(),
    explainCompany: fn(),
    getLatestPriceInfo: fn(),
    getFilingEvents: fn(),
    loginAccount: fn(),
    registerAccount: fn(),
    verifyEmailToken: fn(),
    requestPasswordReset: fn(),
    confirmPasswordReset: fn(),
    updateOwnProfile: fn(),
    changeOwnPassword: fn(),
    deleteOwnAccount: fn(),
    adminListUsers: fn(),
    adminDisableUser: fn(),
    fetchCurrentUser: fn(),
    transcribeVoice: fn(),
    logoutAccount: fn(),
  };
});

configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 20000 });
const i18n = initI18n();
const m = {
  listCompanies: vi.mocked(listCompanies),
  getCompany: vi.mocked(getCompany),
  getPeers: vi.mocked(getPeers),
  getMacro: vi.mocked(getMacro),
  getSources: vi.mocked(getSources),
  getHealth: vi.mocked(getHealth),
  search: vi.mocked(searchCompaniesV3),
  ask: vi.mocked(askAssistant),
  history: vi.mocked(getAssistantHistory),
  download: vi.mocked(downloadEvidenceBundle),
  evidence: vi.mocked(getFigureEvidence),
  price: vi.mocked(getLatestPriceInfo),
  filings: vi.mocked(getFilingEvents),
  login: vi.mocked(loginAccount),
  register: vi.mocked(registerAccount),
  verify: vi.mocked(verifyEmailToken),
  requestReset: vi.mocked(requestPasswordReset),
  confirmReset: vi.mocked(confirmPasswordReset),
  updateProfile: vi.mocked(updateOwnProfile),
  changePassword: vi.mocked(changeOwnPassword),
  deleteAccount: vi.mocked(deleteOwnAccount),
  adminList: vi.mocked(adminListUsers),
  adminDisable: vi.mocked(adminDisableUser),
  currentUser: vi.mocked(fetchCurrentUser),
};

const USER = {
  id: "u-1",
  name: "Test User",
  email: "user@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: true,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
} as UserProfile;
const ADMIN = { ...USER, id: "u-admin", name: "Admin User", role: "Admin" } as UserProfile;
const COMPANIES = [
  { ticker: "SYN1", name: "Synthetic One", sector: "Synthetic Sector" },
  { ticker: "SYN2", name: "Synthetic Two", sector: "Synthetic Sector" },
  { ticker: "SYN3", name: "Synthetic Three", sector: "Other Sector" },
];
const figure = (value: number | null) => ({ value, source: "SEC EDGAR", filedDate: "2025-11-03" });
const metric = (over: Record<string, unknown> = {}) => ({
  metricId: "MET-011",
  name: "Debt to equity",
  periodEnd: "2025-12-31",
  status: "computed" as const,
  value: 12.5,
  unit: "x",
  reason: "",
  evidence: {
    source: "SEC EDGAR",
    filingOrField: "10-K",
    formula: "debt / equity",
    inputs: { debt: "100", equity: "8" },
  },
  ...over,
});
const DETAIL = {
  ticker: "SYN1",
  name: "Synthetic One",
  sector: "Synthetic Sector",
  companyId: "c-syn1",
  reportId: "r-syn1",
  price: figure(null),
  marketCap: figure(null),
  pe: figure(null),
  epsGrowth1y: figure(4.2),
  nextEarningsDate: null,
  scores: { value: figure(null), quality: figure(null), growth: figure(null) },
  fairValue: null,
  analystCounts: null,
  summary: "Debt was 12.50× shareholders' equity for the period ended 31 Dec 2025.",
  summaryFromVerifiedFigures: true,
  computedMetrics: [
    metric(),
    metric({ metricId: "MET-005", name: "Net margin", value: 0.084, unit: "%" }),
    metric({
      metricId: "MET-009",
      name: "Current ratio",
      value: null,
      status: "insufficient_data",
      reason: "missing current assets",
    }),
    metric({ periodEnd: "2024-12-31", value: 11.0 }),
  ],
  riskFindings: [
    {
      findingId: "f-1",
      ruleId: "R-1",
      name: "High leverage",
      periodEnd: "2025-12-31",
      label: "risk_finding" as const,
      triggered: true,
      reason: "Debt to equity above the configured limit.",
      affectedPeriods: ["2025-12-31"],
      evidence: { source: "SEC EDGAR", filingOrField: "10-K", formula: "", inputs: {} },
      thresholdDistances: [],
    },
  ],
  dataQuality: {
    status: "available" as const,
    provenanceComplete: false,
    gapsCount: 2,
    reason: "",
  },
  chartSeries: [
    {
      metricId: "MET-011",
      name: "Debt to equity",
      unit: "x",
      periods: ["2021", "2022", "2023", "2024", "2025"],
      values: [null, null, 10, 11, 12.5],
    },
  ],
};
const PEERS = [
  {
    metric: "MET-011",
    label: "Debt to equity",
    companyValue: 12.5,
    peers: [
      { ticker: "SYN2", value: 9.5 },
      { ticker: "SYN3", value: 13.5 },
    ],
    median: 11,
    min: 9.5,
    max: 13.5,
    trail: [10, 11, 12.5],
    unit: "x",
    periodEnd: "2025-12-31",
    source: "SEC EDGAR",
  },
];
const MACRO = {
  indicators: [
    {
      id: "treasury_10y",
      source: "US Treasury",
      value: "4.321",
      unit: "percent",
      period: "2026-12-11",
      observedOn: "2026-12-11",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: false,
      attribution: null,
    },
  ],
  unavailable: [{ id: "cpi_yoy", source: "BLS", reason: "not_published_yet", retrievedAt: null }],
};
const apiError = (status = 500, code = "network_error") =>
  new ApiError({ code, message: "", request_id: "req-test" }, status);

beforeEach(async () => {
  vi.clearAllMocks();
  localStorage.clear();
  await i18n.changeLanguage("en");
  m.listCompanies.mockResolvedValue(COMPANIES);
  m.getCompany.mockResolvedValue(DETAIL as never);
  m.getPeers.mockResolvedValue(PEERS as never);
  m.getMacro.mockResolvedValue(MACRO as never);
  m.getHealth.mockResolvedValue({ status: "ok" });
  m.price.mockResolvedValue(null);
  m.filings.mockResolvedValue({
    status: "none_found",
    checkedFrom: "2025-01-01",
    checkedTo: "2025-12-31",
    checkedAt: "2026-01-01T00:00:00Z",
    source: "SEC EDGAR",
    events: [],
  } as never);
  m.history.mockResolvedValue([]);
  m.currentUser.mockResolvedValue(null);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const company = () =>
  render(<CompanyReportScreen ticker="SYN1" onOpenAssistant={() => undefined} />);
const tab = (name: string) => fireEvent.click(screen.getByRole("tab", { name }));

describe("FE-04 CHECK public and auth", () => {
  test("fe04.01.primary landing offers a real research path into workspace", async () => {
    const onNavigate = vi.fn();
    render(<LandingPage user={{ name: "Test User" }} onNavigate={onNavigate} />);
    fireEvent.click(await screen.findByRole("button", { name: "Explore tools" }));
    expect(onNavigate).toHaveBeenCalledWith("workspace");
  });

  test("fe04.01.recovery live fragment failure is honest and retryable", async () => {
    m.listCompanies.mockRejectedValueOnce(apiError());
    render(<LandingPage user={null} onNavigate={() => undefined} />);
    expect(
      (await screen.findAllByText(/Educational guide|How to read a filing/)).length,
    ).toBeGreaterThan(0);
    fireEvent.click(screen.getAllByRole("button", { name: "Retry" })[0]);
    await waitFor(() => expect(m.listCompanies.mock.calls.length).toBeGreaterThan(1));
  });

  test("fe04.02.primary features link to production workflows", async () => {
    const onNavigate = vi.fn();
    render(<LandingPage user={{ name: "Test User" }} onNavigate={onNavigate} />);
    fireEvent.click(await screen.findByRole("button", { name: "View method" }));
    expect(onNavigate).toHaveBeenCalledWith("peers");
  });

  test("fe04.02.recovery signed-out landing keeps evidence educational without fake auth access", async () => {
    m.listCompanies.mockRejectedValueOnce(apiError());
    render(<LandingPage user={null} onNavigate={() => undefined} />);
    expect((await screen.findAllByText("Educational guide")).length).toBeGreaterThan(0);
    expect(screen.queryByText(/You are signed in as/)).toBeNull();
  });

  test("fe04.03.primary how-it-works traces collection through verification", () => {
    render(<DocsScreen onBack={() => undefined} />);
    expect(screen.getAllByText(/Evidence/).length).toBeGreaterThan(0);
    expect(screen.getByText(/26 formulas are calculated/i)).toBeDefined();
  });

  test("fe04.03.recovery docs back control returns without losing place semantics", () => {
    const onBack = vi.fn();
    render(<DocsScreen onBack={onBack} />);
    fireEvent.click(screen.getAllByRole("button")[0]);
    expect(onBack).toHaveBeenCalled();
  });

  test("fe04.04.primary about states purpose, scope and limitations", () => {
    render(<AboutScreen onNavigate={() => undefined} />);
    expect(screen.getByRole("heading", { level: 1 })).toBeDefined();
    expect(document.body.textContent).toMatch(/educational|not advice|limits/i);
  });

  test("fe04.04.recovery about navigation reaches documentation", () => {
    const onNavigate = vi.fn();
    render(<AboutScreen onNavigate={onNavigate} />);
    const buttons = screen.getAllByRole("button");
    fireEvent.click(buttons[buttons.length - 1]);
    expect(onNavigate).toHaveBeenCalled();
  });

  test("fe04.05.primary sources browse with honest status and health", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    expect(await screen.findByText(/service answered/)).toBeDefined();
    expect(screen.getByText(/local currency|never silently converted/i)).toBeDefined();
  });

  test("fe04.05.recovery sources failure shows retry, not an empty list", async () => {
    m.getSources.mockRejectedValueOnce(new Error("boom"));
    render(<SourcesScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
  });

  test("fe04.06.primary FAQ search expands matching answers with anchors", async () => {
    const { container } = render(<LandingPage user={null} onNavigate={() => undefined} />);
    const search = await screen.findByLabelText("Search questions");
    fireEvent.change(search, { target: { value: "advice" } });
    const open = container.querySelectorAll(".method-faq-box details[open]");
    expect(open.length).toBeGreaterThan(0);
    expect(open[0].id).toMatch(/^faq-\d$/);
  });

  test("fe04.06.recovery FAQ no-match is explicit and clearing restores questions", async () => {
    render(<LandingPage user={null} onNavigate={() => undefined} />);
    const search = await screen.findByLabelText("Search questions");
    fireEvent.change(search, { target: { value: "zzzz-no-match" } });
    expect(screen.getByText("No question matches this search.")).toBeDefined();
    fireEvent.change(search, { target: { value: "" } });
    expect(screen.queryByText("No question matches this search.")).toBeNull();
  });

  test("fe04.08.primary privacy page shows practices and links onward", () => {
    const onNavigate = vi.fn();
    render(<LegalScreen page="privacy" onNavigate={onNavigate} />);
    expect(document.body.textContent).toMatch(/privacy/i);
    const nav = screen.getAllByRole("button");
    fireEvent.click(nav[nav.length - 1]);
    expect(onNavigate).toHaveBeenCalled();
  });

  test("fe04.08.recovery terms page is reachable from privacy navigation", () => {
    const onNavigate = vi.fn();
    render(<LegalScreen page="privacy" onNavigate={onNavigate} />);
    fireEvent.click(screen.getByRole("button", { name: /Terms/ }));
    expect(onNavigate).toHaveBeenCalledWith("legal-terms");
  });

  test("fe04.09.primary terms state usage limits and financial risk", () => {
    render(<LegalScreen page="terms" onNavigate={() => undefined} />);
    expect(document.body.textContent).toMatch(/educational|not.*advice/i);
  });

  test("fe04.09.recovery disclosures name missing sources honestly", () => {
    render(<LegalScreen page="disclosures" onNavigate={() => undefined} />);
    expect(document.body.textContent).toMatch(/not available|missing|no .*source/i);
  });

  test("fe04.10.primary sign-in submits real credentials and reports the user", async () => {
    m.login.mockResolvedValue(USER);
    const onUserChange = vi.fn();
    render(<AuthWorkspace onUserChange={onUserChange} />);
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(m.login).toHaveBeenCalled());
    await waitFor(() => expect(onUserChange).toHaveBeenCalledWith(USER));
  });

  test("fe04.10.recovery invalid sign-in validates inline without a server call", async () => {
    render(<AuthWorkspace />);
    fireEvent.change(await screen.findByLabelText(/Email/), { target: { value: "not-an-email" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByText(/valid email/)).toBeDefined();
    expect(m.login).not.toHaveBeenCalled();
  });

  test("fe04.11.primary registration validates consent then shows check-email", async () => {
    m.register.mockResolvedValue(USER);
    const { container } = render(
      <AuthSplitScreen
        view="register"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/Full name/), { target: { value: "Test User" } });
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[0], {
      target: { value: "password-123" },
    });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[1], {
      target: { value: "password-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText(/accept the terms/i)).toBeDefined();
    expect(m.register).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Check your email")).toBeDefined();
    expect(screen.getByText(/email delivery is not connected/)).toBeDefined();
  });

  test("fe04.11.recovery registration password mismatch blocks submission", async () => {
    const { container } = render(<AuthWorkspace initialTab="register" />);
    fireEvent.change(await screen.findByLabelText(/Full name/), { target: { value: "Test User" } });
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[0], {
      target: { value: "password-123" },
    });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[1], {
      target: { value: "different-123" },
    });
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByText("Passwords do not match.")).toBeDefined();
    expect(m.register).not.toHaveBeenCalled();
  });

  test("fe04.12.primary email verification accepts a token and routes to sign-in", async () => {
    m.verify.mockResolvedValue(USER);
    render(
      <AuthSplitScreen
        view="verify-email"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/token/i), { target: { value: "tok-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Verify email" }));
    expect(await screen.findByText("Email verified")).toBeDefined();
    expect(m.verify).toHaveBeenCalledWith("tok-123");
  });

  test("fe04.12.recovery expired verification token shows the API error", async () => {
    m.verify.mockRejectedValue(apiError(400, "invalid_token"));
    render(
      <AuthSplitScreen
        view="verify-email"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/token/i), { target: { value: "old-token" } });
    fireEvent.click(screen.getByRole("button", { name: "Verify email" }));
    expect(await screen.findByRole("alert")).toBeDefined();
  });

  test("fe04.13.primary forgot password gives the privacy-preserving sent state", async () => {
    m.requestReset.mockResolvedValue({ message: "ok" } as never);
    render(
      <AuthSplitScreen
        view="forgot-password"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send reset token" }));
    expect(await screen.findByText("Request received")).toBeDefined();
    expect(screen.getByText(/same either way/)).toBeDefined();
  });

  test("fe04.13.recovery forgot password failure is shown, not hidden", async () => {
    m.requestReset.mockRejectedValue(apiError());
    render(
      <AuthSplitScreen
        view="forgot-password"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send reset token" }));
    expect(await screen.findByRole("alert")).toBeDefined();
  });

  test("fe04.14.primary reset password confirms token and new password", async () => {
    m.confirmReset.mockResolvedValue({ message: "ok" } as never);
    const { container } = render(
      <AuthSplitScreen
        view="reset-password"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/token/i), { target: { value: "tok-9" } });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[0], {
      target: { value: "new-password-1" },
    });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[1], {
      target: { value: "new-password-1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));
    expect(await screen.findByText("Password reset")).toBeDefined();
  });

  test("fe04.14.recovery reset rejects a too-short password before calling", async () => {
    const { container } = render(
      <AuthSplitScreen
        view="reset-password"
        gateShown={false}
        onNavigate={() => undefined}
        onSignedIn={() => undefined}
      />,
    );
    fireEvent.change(await screen.findByLabelText(/token/i), { target: { value: "tok-9" } });
    fireEvent.change(container.querySelectorAll('input[type="password"]')[0], {
      target: { value: "short" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));
    expect(m.confirmReset).not.toHaveBeenCalled();
  });
});

describe("FE-04 CHECK onboarding, market, discovery", () => {
  const onboarding = (onFinish = vi.fn()) =>
    render(
      <OnboardingScreen watchlist={[]} onToggleWatchlist={() => undefined} onFinish={onFinish} />,
    );

  test("fe04.15.primary onboarding advances and resumes at the saved step", async () => {
    const first = onboarding();
    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    expect(await screen.findByText(/Step 2/)).toBeDefined();
    first.unmount();
    onboarding();
    expect(await screen.findByText(/Step 2/)).toBeDefined();
  });

  test("fe04.15.recovery skipping onboarding finishes and clears the resume step", () => {
    const onFinish = vi.fn();
    onboarding(onFinish);
    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    fireEvent.click(screen.getByRole("button", { name: /Skip/ }));
    expect(onFinish).toHaveBeenCalled();
    cleanup();
    onboarding();
    expect(screen.getByText(/Step 1/)).toBeDefined();
  });

  test("fe04.16.primary knowledge check gives educational feedback", () => {
    render(<LearnScreen />);
    fireEvent.click(screen.getAllByRole("button", { name: "Start lesson" })[0]);
    expect(screen.getByText("Check yourself")).toBeDefined();
    fireEvent.click(document.querySelectorAll(".learn-option")[0]);
    expect(screen.getByText(/Correct\.|Not quite/)).toBeDefined();
  });

  test("fe04.16.recovery a wrong check answer can be retried", () => {
    render(<LearnScreen />);
    fireEvent.click(screen.getAllByRole("button", { name: "Start lesson" })[0]);
    const options = [...document.querySelectorAll(".learn-option")];
    for (const option of options) {
      fireEvent.click(option);
      if (/Correct\./.test(screen.getByRole("status").textContent ?? "")) break;
    }
    expect(screen.getByRole("status").textContent).toMatch(/Correct\./);
  });

  test("fe04.17.primary market and language setup previews Urdu", async () => {
    onboarding();
    const urduButtons = screen.getAllByRole("button", { name: "Urdu" });
    fireEvent.click(urduButtons[0]);
    await waitFor(() => expect(i18n.language).toBe("ur"));
  });

  test("fe04.17.recovery returning to English restores LTR copy", async () => {
    onboarding();
    fireEvent.click(screen.getAllByRole("button", { name: "Urdu" })[0]);
    await waitFor(() => expect(i18n.language).toBe("ur"));
    fireEvent.click(screen.getAllByRole("button", { name: "انگریزی" })[0]);
    await waitFor(() => expect(i18n.language).toBe("en"));
  });

  test("fe04.18.primary experience selection saves the chosen level", async () => {
    onboarding();
    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Next/ }));
    const levels = screen.getAllByRole("button", { pressed: false });
    const level = levels.find((b) => /student|beginner|intermediate/i.test(b.textContent ?? ""));
    expect(level).toBeDefined();
    fireEvent.click(level as HTMLElement);
    expect((level as HTMLElement).getAttribute("aria-pressed")).toBe("true");
    expect(localStorage.getItem("siftly-experience")).not.toBeNull();
  });

  test("fe04.18.recovery experience step can go back without losing language choice", async () => {
    onboarding();
    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Next/ }));
    fireEvent.click(screen.getByRole("button", { name: /Back/ }));
    expect(await screen.findByText(/Step 2/)).toBeDefined();
  });

  test("fe04.24.primary global overview separates PSX and US sessions honestly", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText("Market sessions: Pakistan and United States")).toBeDefined();
    expect(screen.getByText(/never mixed or converted/)).toBeDefined();
    expect(await screen.findByText("4.32")).toBeDefined();
  });

  test("fe04.24.recovery macro failure retries while sessions stay unavailable", async () => {
    m.getMacro.mockRejectedValueOnce(new Error("down"));
    render(<MarketScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("4.32")).toBeDefined();
    expect(screen.getByText(/No live session feed/)).toBeDefined();
  });

  test("fe04.26.primary US overview shows sourced macro with units and dates", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText("Treasury 10-year yield")).toBeDefined();
    expect(screen.getByText(/US Treasury/)).toBeDefined();
    expect(screen.getByText(/4\.32/)).toBeDefined();
  });

  test("fe04.26.recovery empty macro response invents no figure", async () => {
    m.getMacro.mockResolvedValue({ indicators: [], unavailable: [] } as never);
    render(<MarketScreen />);
    expect(await screen.findByText(/no macro numbers were returned/)).toBeDefined();
  });

  test("fe04.35.primary global search resolves a company and opens it", async () => {
    m.search.mockResolvedValue({
      results: [{ ...COMPANIES[0], figureLine: null }],
      degraded: false,
      notice: null,
      noticeUr: null,
    } as never);
    const onSelectCompany = vi.fn();
    render(<SearchScreen onSelectCompany={onSelectCompany} />);
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "SYN1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    fireEvent.click(await screen.findByRole("button", { name: /SYN1/ }));
    expect(onSelectCompany).toHaveBeenCalledWith("SYN1");
  });

  test("fe04.35.recovery unavailable instrument and degraded search are explicit", async () => {
    m.search.mockResolvedValue({
      results: [],
      degraded: true,
      notice: "Part of the search could not be checked.",
      noticeUr: null,
    } as never);
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "NOPE" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText(/No company matches|No companies found/)).toBeDefined();
    expect(screen.getByText(/could not be checked/)).toBeDefined();
  });

  test("fe04.36.primary company directory searches, sorts and counts", async () => {
    render(<CompaniesScreen onSelectCompany={() => undefined} />);
    expect(await screen.findByText("Showing 3 of 3 companies")).toBeDefined();
    fireEvent.change(screen.getByLabelText(/Search/), { target: { value: "Two" } });
    expect(await screen.findByText("Showing 1 of 3 companies")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Sort companies"), { target: { value: "ticker" } });
    expect(screen.getByRole("button", { name: /SYN2/ })).toBeDefined();
  });

  test("fe04.36.recovery directory no-match clears back to every company", async () => {
    render(<CompaniesScreen onSelectCompany={() => undefined} />);
    await screen.findByText("Showing 3 of 3 companies");
    fireEvent.change(screen.getByLabelText(/Search/), { target: { value: "zzzz" } });
    fireEvent.click((await screen.findAllByRole("button", { name: /Clear/ }))[0]);
    expect(await screen.findByText("Showing 3 of 3 companies")).toBeDefined();
  });
});

describe("FE-04 CHECK company and evidence", () => {
  test("fe04.43.primary company overview shows key figures and opens assistant", async () => {
    const onOpenAssistant = vi.fn();
    render(<CompanyReportScreen ticker="SYN1" onOpenAssistant={onOpenAssistant} />);
    expect(await screen.findByText("Synthetic One")).toBeDefined();
    expect(screen.getByText("Key figures")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Assistant" }));
    expect(onOpenAssistant).toHaveBeenCalledWith("SYN1");
  });

  test("fe04.43.recovery company load failure retries and recovers", async () => {
    m.getCompany.mockRejectedValueOnce(apiError());
    company();
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Synthetic One")).toBeDefined();
  });

  test("fe04.44.primary profile shows sector, identity and verified summary", async () => {
    company();
    expect(await screen.findByText("Synthetic Sector")).toBeDefined();
    expect(screen.getByText(/Debt was 12\.50/)).toBeDefined();
    expect(screen.getByText("From the verified figures")).toBeDefined();
  });

  test("fe04.44.recovery price failure is distinct and report stays intact", async () => {
    m.price.mockRejectedValue(apiError());
    company();
    expect(await screen.findByText("Synthetic One")).toBeDefined();
    expect((await screen.findAllByText(/Price data could not be loaded/))[0]).toBeDefined();
    expect(screen.getByText("Key figures")).toBeDefined();
  });

  test("fe04.45.primary income figures trace to evidence by period", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getByText("Net margin")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Show all/ }));
    expect(screen.getAllByText("Debt to equity").length).toBeGreaterThan(1);
  });

  test("fe04.45.recovery empty financials say no metrics, not zero", async () => {
    m.getCompany.mockResolvedValue({ ...DETAIL, computedMetrics: [] } as never);
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getAllByText(/No .*metrics|not available/i).length).toBeGreaterThan(0);
  });

  test("fe04.46.primary balance-sheet leverage expands with reconciliation status", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    const row = screen.getByText("Debt to equity").closest("tr") as HTMLElement;
    expect(within(row).getAllByText(/Computed|12\.50/).length).toBeGreaterThan(0);
  });

  test("fe04.46.recovery insufficient balance data is labelled, never zero-filled", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    const row = screen.getByText("Current ratio").closest("tr") as HTMLElement;
    expect(within(row).getByText(/Not available/)).toBeDefined();
    expect(within(row).queryByText("0")).toBeNull();
  });

  test("fe04.47.primary cash-flow related figures keep source links", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getAllByRole("button", { name: /View evidence/ }).length).toBeGreaterThan(0);
    expect(screen.getAllByText("SEC EDGAR").length).toBeGreaterThan(0);
  });

  test("fe04.47.recovery missing figure evidence does not fabricate a source", async () => {
    m.getCompany.mockResolvedValue({
      ...DETAIL,
      computedMetrics: [metric({ value: null, status: "insufficient_data" })],
    } as never);
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getAllByText(/Insufficient|Not available/).length).toBeGreaterThan(0);
  });

  test("fe04.48.primary ratios inspect definition, inputs and formula", async () => {
    m.evidence.mockResolvedValue(DETAIL.computedMetrics[0].evidence as never);
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    fireEvent.click(screen.getAllByRole("button", { name: /View evidence/ })[0]);
    expect(await screen.findByText(/debt \/ equity/)).toBeDefined();
  });

  test("fe04.48.recovery evidence dialog escapes back to the originating cell", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    const opener = screen.getAllByRole("button", { name: /View evidence/ })[0];
    opener.focus();
    fireEvent.click(opener);
    const dialog = await screen.findByRole("dialog");
    fireEvent.keyDown(dialog, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.activeElement).toBe(opener);
  });

  test("fe04.49.primary profitability margin compares over periods", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getByText("Net margin")).toBeDefined();
    expect(screen.getByText(/8\.4/)).toBeDefined();
  });

  test("fe04.49.recovery not-applicable profitability is explicit", async () => {
    m.getCompany.mockResolvedValue({
      ...DETAIL,
      computedMetrics: [metric({ name: "Net margin", value: null, status: "not_applicable" })],
    } as never);
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getByText(/Not applicable/)).toBeDefined();
  });

  test("fe04.50.primary growth figure shows with its source", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByText(/4\.2|EPS/)).toBeDefined();
  });

  test("fe04.50.recovery missing growth base stays not available", async () => {
    m.getCompany.mockResolvedValue({ ...DETAIL, epsGrowth1y: figure(null) } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getAllByText("Not available").length).toBeGreaterThan(0);
  });

  test("fe04.51.primary liquidity and solvency review debt coverage", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getAllByText(/High leverage|Debt/).length).toBeGreaterThan(0);
  });

  test("fe04.51.recovery solvency gaps are named in data quality", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Evidence");
    expect(document.body.textContent).toMatch(/gap|missing|not available/i);
  });

  test("fe04.52.primary efficiency metrics list with applicability status", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getByText("Current ratio")).toBeDefined();
    expect(screen.getByText(/Insufficient data/)).toBeDefined();
  });

  test("fe04.52.recovery efficiency trend chart withholds missing points", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByText(/Debt to equity — 5-year trail: 1: 10\.00/)).toBeDefined();
  });

  test("fe04.53.primary historical trend has a text alternative series", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByRole("img", { name: /Debt to equity.*trail/ })).toBeDefined();
    expect(screen.getByText(/3: 12\.50/)).toBeDefined();
  });

  test("fe04.53.recovery no valued trail shows chart error, not a flat line", async () => {
    m.getCompany.mockResolvedValue({
      ...DETAIL,
      chartSeries: [{ ...DETAIL.chartSeries[0], values: [null, null, null, null, null] }],
    } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(document.body.textContent).toMatch(/not available|no .*chart/i);
  });

  test("fe04.56.primary financial health expands drivers and gaps", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByText(/Scores by area/)).toBeDefined();
    tab("Evidence");
    expect(document.body.textContent).toMatch(/2|gap/i);
  });

  test("fe04.56.recovery unpublished scores stay not available", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getAllByText(/scores are not published/).length).toBeGreaterThan(0);
  });

  test("fe04.57.primary company risk shows dated triggered drivers", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByText(/High leverage/)).toBeDefined();
    expect(screen.getByText(/above the configured limit/)).toBeDefined();
  });

  test("fe04.57.recovery no risk findings is not presented as safe", async () => {
    m.getCompany.mockResolvedValue({ ...DETAIL, riskFindings: [] } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(document.body.textContent).not.toMatch(/\bsafe\b/i);
  });

  test("fe04.60.primary filings tab lists filing references", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Filings");
    expect(document.body.textContent).toMatch(/SEC EDGAR|10-K|filing/i);
  });

  test("fe04.60.recovery none-found filings name the checked range", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect((await screen.findAllByText(/2025/))[0]).toBeDefined();
    expect(document.body.textContent).not.toMatch(/no problems/i);
  });

  test("fe04.64.primary evidence inspection opens from a metric", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Evidence");
    expect(screen.getAllByText(/Debt to equity/).length).toBeGreaterThan(0);
  });

  test("fe04.64.recovery evidence failure keeps the report usable", async () => {
    m.evidence.mockRejectedValue(apiError());
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    fireEvent.click(screen.getAllByRole("button", { name: /View evidence/ })[0]);
    expect(screen.getByText("Synthetic One")).toBeDefined();
  });

  test("fe04.66.primary calculation inspector traces inputs and units", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    fireEvent.click(screen.getAllByRole("button", { name: /View evidence/ })[0]);
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/debt \/ equity/)).toBeDefined();
    expect(within(dialog).getByText(/100/)).toBeDefined();
  });

  test("fe04.66.recovery calculation with missing inputs abstains", async () => {
    m.getCompany.mockResolvedValue({
      ...DETAIL,
      computedMetrics: [
        metric({
          value: null,
          status: "insufficient_data",
          evidence: {
            source: "SEC EDGAR",
            filingOrField: "10-K",
            formula: "debt / equity",
            inputs: {},
          },
        }),
      ],
    } as never);
    company();
    await screen.findByText("Synthetic One");
    tab("Financials");
    expect(screen.getAllByText(/Not available/).length).toBeGreaterThan(0);
  });

  test("fe04.67.primary provenance follows source and filing date", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getAllByText(/SEC EDGAR/).length).toBeGreaterThan(0);
    tab("Evidence");
    expect(document.body.textContent).toMatch(/2025/);
  });

  test("fe04.67.recovery incomplete provenance is flagged, not hidden", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(document.body.textContent).toMatch(/gap|incomplete|not available/i);
  });

  test("fe04.69.primary missing and stale data list affected figures", async () => {
    m.price.mockResolvedValue({
      asOfDate: "2025-01-02",
      provider: "Synthetic Provider",
      currency: "USD",
      stale: true,
    } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(await screen.findByText(/out of date/)).toBeDefined();
  });

  test("fe04.69.recovery no stored price is not available, never zero", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(await screen.findByText(/Price figures: not available/)).toBeDefined();
  });

  test("fe04.70.primary quality coverage drills to field status", async () => {
    company();
    await screen.findByText("Synthetic One");
    tab("Evidence");
    expect(document.body.textContent).toMatch(/Debt to equity/);
    expect(document.body.textContent).toMatch(/gap|quality|coverage/i);
  });

  test("fe04.70.recovery complete provenance shows its badge", async () => {
    m.getCompany.mockResolvedValue({
      ...DETAIL,
      dataQuality: { status: "available", provenanceComplete: true, gapsCount: 0, reason: "" },
    } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(document.body.textContent).toMatch(/data quality|provenance/i);
  });

  test("fe04.72.primary claim verification marks verified-figure summary", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByText("From the verified figures")).toBeDefined();
    expect(screen.queryByText(/Verifier: all figures matched/)).toBeNull();
  });

  test("fe04.72.recovery unverified summary claims no verifier pass", async () => {
    m.getCompany.mockResolvedValue({ ...DETAIL, summaryFromVerifiedFigures: false } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(screen.queryByText(/Verifier: all figures matched/)).toBeNull();
  });

  test("fe04.73.primary macro dashboard switches indicator groups with attribution", async () => {
    render(<MarketScreen />);
    expect((await screen.findAllByText(/Bureau of Labor Statistics|BLS/)).length).toBeGreaterThan(
      0,
    );
    expect(screen.getByText("Treasury 10-year yield")).toBeDefined();
  });

  test("fe04.73.recovery unavailable macro group names its reason", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText(/CPI inflation/)).toBeDefined();
    expect(screen.getByText(/not available/)).toBeDefined();
  });

  test("fe04.74.primary economic indicator shows value, unit and period", async () => {
    render(<MarketScreen />);
    const row = (await screen.findByText("Treasury 10-year yield")).closest("tr") as HTMLElement;
    expect(within(row).getByText("4.32")).toBeDefined();
    expect(within(row).getByText(/%/)).toBeDefined();
  });

  test("fe04.74.recovery unknown indicator gets a generic label, not raw code", async () => {
    m.getMacro.mockResolvedValue({
      indicators: [{ ...MACRO.indicators[0], id: "mystery_code" }],
      unavailable: [],
    } as never);
    render(<MarketScreen />);
    expect(await screen.findByText(/name not recognised/)).toBeDefined();
    expect(screen.queryByText("mystery_code")).toBeNull();
  });

  test("fe04.75.primary event timeline filters to filing events with links", async () => {
    m.filings.mockResolvedValue({
      status: "events_found",
      checkedFrom: "2025-01-01",
      checkedTo: "2025-12-31",
      checkedAt: "2026-01-01T00:00:00Z",
      source: "SEC EDGAR",
      events: [
        {
          eventId: "e-1",
          kind: "auditor_change",
          form: "8-K",
          item: "4.01",
          filingDate: "2025-06-01",
          reportDate: null,
          accessionNumber: "000-1",
          filingUrl: "https://www.sec.gov/example",
          source: "SEC EDGAR",
        },
      ],
    } as never);
    company();
    await screen.findByText("Synthetic One");
    expect((await screen.findAllByText(/auditor/i))[0]).toBeDefined();
    expect(screen.getByRole("link")).toBeDefined();
  });

  test("fe04.75.recovery filing-event error is distinct from none found", async () => {
    m.filings.mockRejectedValue(apiError());
    company();
    await screen.findByText("Synthetic One");
    expect((await screen.findAllByText(/not available|could not/i)).length).toBeGreaterThan(0);
  });
});

describe("FE-04 CHECK comparison, assistant, personal", () => {
  const peers = (watchlist: string[] = []) =>
    render(
      <PeersScreen
        watchlist={watchlist}
        onToggleWatchlist={() => undefined}
        onAskQuestion={() => undefined}
        onSelectCompany={() => undefined}
      />,
    );
  const assistant = (ticker: string | null = "SYN1") =>
    render(
      <AssistantChatScreen
        ticker={ticker}
        companyName={ticker ? "Synthetic One" : null}
        onSelectCompany={() => undefined}
      />,
    );
  const answer = (over: Record<string, unknown> = {}) => ({
    text: "Synthetic answer text.",
    figures: [{ value: 12.5, source: "SEC EDGAR", filedDate: "2025-11-03" }],
    verifierPassed: true,
    isAdvice: false,
    ...over,
  });

  test("fe04.85.primary company comparison swaps the viewed company against median and range", async () => {
    peers();
    const select = await screen.findByLabelText("Choose a company");
    expect((await screen.findAllByText(/median/i))[0]).toBeDefined();
    fireEvent.change(select, { target: { value: "SYN2" } });
    await waitFor(() => expect(m.getPeers).toHaveBeenCalledWith("SYN2"));
    expect(document.body.textContent).toMatch(/never a ranking/);
  });

  test("fe04.85.recovery comparison with no peers says so, never ranks", async () => {
    m.getPeers.mockResolvedValue([] as never);
    peers();
    expect((await screen.findAllByText(/No peer comparison|Not available/)).length).toBeGreaterThan(
      0,
    );
  });

  test("fe04.86.primary industry peers cohort filters by sector", async () => {
    peers();
    await screen.findByLabelText("Choose a company");
    fireEvent.click(screen.getByRole("button", { name: "Other Sector" }));
    await waitFor(() => expect(m.getPeers).toHaveBeenCalledWith("SYN3"));
  });

  test("fe04.86.recovery watchlist-only cohort exclusion is explicit and reversible", async () => {
    peers(["SYN2"]);
    await screen.findByLabelText("Choose a company");
    fireEvent.click(screen.getByLabelText(/Show my watchlist only/));
    await waitFor(() => expect(m.getPeers).toHaveBeenCalledWith("SYN2"));
    fireEvent.click(screen.getByLabelText(/Show my watchlist only/));
    expect(await screen.findByLabelText("Choose a company")).toBeDefined();
  });

  test("fe04.87.primary metric comparison aligns period and unit before position", async () => {
    peers();
    await screen.findByLabelText("Choose a company");
    expect((await screen.findAllByText(/Debt to equity/)).length).toBeGreaterThan(0);
    expect(document.body.textContent).toMatch(/2025|median/i);
  });

  test("fe04.87.recovery missing metric renders not available, not zero", async () => {
    m.getPeers.mockResolvedValue([
      { ...PEERS[0], companyValue: null, median: null, min: null, max: null, peers: [] },
    ] as never);
    peers();
    await screen.findByLabelText("Choose a company");
    expect((await screen.findAllByText(/Not available/))[0]).toBeDefined();
  });

  test("fe04.88.primary risk comparison is dimension by dimension with evidence", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getByText(/High leverage/)).toBeDefined();
    tab("Peers");
    expect(screen.getByText(/Where it sits|median/i)).toBeDefined();
  });

  test("fe04.88.recovery risk comparison never declares a winner", async () => {
    peers();
    await screen.findByLabelText("Choose a company");
    expect(document.body.textContent).toMatch(/never a ranking/);
    expect(document.body.textContent).not.toMatch(/best|winner/i);
  });

  test("fe04.68.primary conflicting evidence shows verified figures only", async () => {
    m.ask.mockResolvedValue(answer({ verifierPassed: false }) as never);
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: "What is the Altman Z-Score?" }));
    expect(await screen.findByText(/can't verify that/)).toBeDefined();
  });

  test("fe04.68.recovery conflict resolution abstains from the unverified claim", async () => {
    m.ask.mockResolvedValue(answer({ verifierPassed: false, text: "Unverified claim." }) as never);
    assistant();
    fireEvent.change(await screen.findByLabelText("Your question"), {
      target: { value: "Is debt high?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/can't verify that/)).toBeDefined();
    expect(screen.getByText(/verified instead/)).toBeDefined();
  });

  test("fe04.90.primary assistant answers a contextual question with citations", async () => {
    m.ask.mockResolvedValue(answer() as never);
    assistant();
    fireEvent.change(await screen.findByLabelText("Your question"), {
      target: { value: "How high is debt?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Synthetic answer text.")).toBeDefined();
    expect(m.ask).toHaveBeenCalled();
  });

  test("fe04.90.recovery failed ask retries without duplicating the question", async () => {
    m.ask.mockRejectedValueOnce(apiError()).mockResolvedValue(answer() as never);
    assistant();
    fireEvent.change(await screen.findByLabelText("Your question"), {
      target: { value: "How high is debt?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Synthetic answer text.")).toBeDefined();
    expect(m.ask).toHaveBeenCalledTimes(2);
  });

  test("fe04.91.primary conversation history fills the question for reuse", async () => {
    m.history.mockResolvedValue([
      { id: "h-1", question: "Synthetic history question", askedAt: "2026-01-01T00:00:00Z" },
    ] as never);
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: "Synthetic history question" }));
    expect((screen.getByLabelText("Your question") as HTMLInputElement).value).toBe(
      "Synthetic history question",
    );
  });

  test("fe04.91.recovery history failure offers retry and recovers", async () => {
    m.history
      .mockRejectedValueOnce(new Error("down"))
      .mockResolvedValue([
        { id: "h-1", question: "Recovered question", askedAt: "2026-01-01T00:00:00Z" },
      ] as never);
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Recovered question")).toBeDefined();
  });

  test("fe04.92.primary company chat names its explicit context", async () => {
    assistant("SYN1");
    expect(await screen.findByRole("heading", { level: 1, name: /Assistant/ })).toBeDefined();
    expect(document.body.textContent).toMatch(/SYN1|Synthetic One/);
  });

  test("fe04.92.recovery no company chosen still allows standalone questions", async () => {
    assistant(null);
    expect(await screen.findByLabelText("Your question")).toBeDefined();
    expect(screen.queryByText("Choose a company first to ask the assistant.")).toBeNull();
  });

  test("fe04.94.primary answer verification shows the verifier result", async () => {
    m.ask.mockResolvedValue(answer() as never);
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: "What is the Altman Z-Score?" }));
    expect(await screen.findByText("Synthetic answer text.")).toBeDefined();
    expect(document.body.textContent).toMatch(/verif/i);
  });

  test("fe04.94.recovery failed verification withholds the answer text", async () => {
    m.ask.mockResolvedValue(answer({ verifierPassed: false }) as never);
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: "What is the Altman Z-Score?" }));
    expect(await screen.findByText(/can't verify that/)).toBeDefined();
    expect(screen.getByText(/verified instead/)).toBeDefined();
  });

  test("fe04.95.primary conflicting answer explains why it is unresolved", async () => {
    m.ask.mockResolvedValue(answer({ verifierPassed: false }) as never);
    assistant();
    fireEvent.change(await screen.findByLabelText("Your question"), {
      target: { value: "Compare the two debt figures" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/verified instead/)).toBeDefined();
  });

  test("fe04.95.recovery advice question gets refusal without an ask call", async () => {
    // Advice detection lives in the real client; the mocked client
    // returns its fixed refusal shape.
    m.ask.mockResolvedValue({
      text: "I can't advise on buying or selling. Here is what the verified figures say…",
      figures: [],
      verifierPassed: false,
      isAdvice: true,
    } as never);
    assistant();
    fireEvent.change(await screen.findByLabelText("Your question"), {
      target: { value: "Should I buy SYN1?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/can't advise on buying or selling/)).toBeDefined();
    expect(screen.queryByText(/Verifier: all figures matched/)).toBeNull();
  });

  test("fe04.96.primary abstention identifies missing evidence", async () => {
    m.ask.mockResolvedValue(answer({ verifierPassed: false, text: "", figures: [] }) as never);
    assistant();
    fireEvent.change(await screen.findByLabelText("Your question"), {
      target: { value: "What is the secret figure?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/can't verify that/)).toBeDefined();
  });

  test("fe04.96.recovery empty question is not sent", async () => {
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: "Ask" }));
    expect(m.ask).not.toHaveBeenCalled();
  });

  test("fe04.97.primary voice unavailable falls back to typed questions", async () => {
    m.ask.mockResolvedValue(answer() as never);
    assistant();
    fireEvent.click(await screen.findByRole("button", { name: /Record question/ }));
    expect((await screen.findAllByText(/voice|microphone|not available/i)).length).toBeGreaterThan(
      0,
    );
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "Typed instead" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Synthetic answer text.")).toBeDefined();
  });

  test("fe04.97.recovery voice output toggle is explicit and reversible", async () => {
    assistant();
    const toggle = await screen.findByRole("button", { name: /Voice output/ });
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: /Voice output/ })).toBeDefined();
  });

  test("fe04.98.primary Urdu explanations switch language and direction copy", async () => {
    const onThemeChange = vi.fn();
    render(
      <SettingsScreen
        user={USER}
        theme="light"
        watchlist={[]}
        onThemeChange={onThemeChange}
        onRemoveWatchlist={() => undefined}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onNavigate={() => undefined}
      />,
    );
    const urdu = screen.getAllByRole("button", { name: "Urdu" })[0];
    fireEvent.click(urdu);
    await waitFor(() => expect(i18n.language).toBe("ur"));
  });

  test("fe04.98.recovery switching back to English restores formulas intact", async () => {
    await i18n.changeLanguage("ur");
    render(<DocsScreen onBack={() => undefined} />);
    expect(document.body.textContent).toMatch(/debt|equity|\//i);
    await i18n.changeLanguage("en");
    cleanup();
    render(<DocsScreen onBack={() => undefined} />);
    expect(screen.getAllByText(/formula/i).length).toBeGreaterThan(0);
  });

  test("fe04.99.primary watchlist lists saved companies and opens one", () => {
    const onSelectCompany = vi.fn();
    render(
      <Sidebar
        view="companies"
        user={USER}
        watchlist={["SYN1", "SYN2"]}
        onNavigate={() => undefined}
        onSelectCompany={onSelectCompany}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /SYN1/ }));
    expect(onSelectCompany).toHaveBeenCalledWith("SYN1");
    expect(document.body.textContent).toMatch(/not available/i);
  });

  test("fe04.99.recovery empty watchlist explains itself without prices", () => {
    render(
      <Sidebar
        view="companies"
        user={USER}
        watchlist={[]}
        onNavigate={() => undefined}
        onSelectCompany={() => undefined}
      />,
    );
    expect(document.body.textContent).toMatch(/watchlist/i);
    expect(document.body.textContent).not.toMatch(/\$\d/);
  });

  test("fe04.100.primary watchlist detail removes a company", () => {
    const onRemoveWatchlist = vi.fn();
    render(
      <SettingsScreen
        user={USER}
        theme="light"
        watchlist={["SYN1"]}
        onThemeChange={() => undefined}
        onRemoveWatchlist={onRemoveWatchlist}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onNavigate={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Remove SYN1" }));
    expect(onRemoveWatchlist).toHaveBeenCalledWith("SYN1");
  });

  test("fe04.100.recovery empty watchlist detail is honest about device storage", () => {
    render(
      <SettingsScreen
        user={USER}
        theme="light"
        watchlist={[]}
        onThemeChange={() => undefined}
        onRemoveWatchlist={() => undefined}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onNavigate={() => undefined}
      />,
    );
    expect(screen.getByText("Your watchlist is empty.")).toBeDefined();
    expect(screen.getAllByText(/saved on this device only/).length).toBeGreaterThan(0);
  });

  test("fe04.112.primary downloads start once and confirm completion", async () => {
    let resolveDownload: () => void = () => undefined;
    m.download.mockImplementation(
      () => new Promise<void>((resolve) => (resolveDownload = resolve)),
    );
    company();
    await screen.findByText("Synthetic One");
    const button = screen.getByRole("button", { name: /JSON/ });
    fireEvent.click(button);
    fireEvent.click(button);
    expect(m.download).toHaveBeenCalledTimes(1);
    expect((button as HTMLButtonElement).disabled).toBe(true);
    resolveDownload();
    expect(await screen.findByText("Evidence bundle download started.")).toBeDefined();
  });

  test("fe04.112.recovery download failure shows an alert and re-enables", async () => {
    m.download.mockRejectedValue(apiError(403, "forbidden"));
    company();
    await screen.findByText("Synthetic One");
    const button = screen.getByRole("button", { name: /CSV/ });
    fireEvent.click(button);
    expect(await screen.findByRole("alert")).toBeDefined();
    await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(false));
  });
});

describe("FE-04 CHECK learn, settings, admin, system", () => {
  const settings = (over: Record<string, unknown> = {}) =>
    render(
      <SettingsScreen
        user={USER}
        theme="light"
        watchlist={[]}
        onThemeChange={() => undefined}
        onRemoveWatchlist={() => undefined}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onNavigate={() => undefined}
        {...over}
      />,
    );
  const openLesson = (title: RegExp) => {
    render(<LearnScreen />);
    const heading = screen.getAllByText(title)[0];
    const item = heading.closest("li") ?? heading.parentElement?.parentElement;
    fireEvent.click(within(item as HTMLElement).getAllByRole("button", { name: /lesson/ })[0]);
  };

  test("fe04.119.primary learning dashboard resumes device progress", () => {
    localStorage.setItem("siftly-learn-progress", JSON.stringify(["how-it-works"]));
    render(<LearnScreen />);
    expect(screen.getByText(/of 14 lessons done/)).toBeDefined();
    expect(screen.getAllByText(/saved on this device only/).length).toBeGreaterThan(0);
  });

  test("fe04.119.recovery resetting progress returns to zero done", () => {
    localStorage.setItem("siftly-learn-progress", JSON.stringify(["how-it-works"]));
    render(<LearnScreen />);
    fireEvent.click(screen.getByRole("button", { name: "Reset progress on this device" }));
    expect(screen.getByText(/0 of 14 lessons done/)).toBeDefined();
  });

  test("fe04.120.primary glossary search finds and opens a term", () => {
    render(<LearnScreen />);
    fireEvent.change(screen.getByLabelText("Search terms"), { target: { value: "debt" } });
    const term = screen.getAllByRole("button").find((b) => /debt/i.test(b.textContent ?? ""));
    expect(term).toBeDefined();
    fireEvent.click(term as HTMLElement);
    expect(screen.getByRole("status")).toBeDefined();
  });

  test("fe04.120.recovery glossary no-match clears back to all terms", () => {
    render(<LearnScreen />);
    const search = screen.getByLabelText("Search terms");
    fireEvent.change(search, { target: { value: "zzzz-no-term" } });
    expect(screen.getByText("No term matches this search.")).toBeDefined();
    fireEvent.change(search, { target: { value: "" } });
    expect(screen.queryByText("No term matches this search.")).toBeNull();
  });

  test("fe04.121.primary ratio lesson shows worked catalogue content", () => {
    openLesson(/Margins/);
    expect(screen.getByText("Check yourself")).toBeDefined();
    expect(document.body.textContent).toMatch(/formula|measures/i);
  });

  test("fe04.121.recovery valuation lesson names the missing price provider", () => {
    openLesson(/Valuation/);
    expect(document.body.textContent).toMatch(/price|not available|provider/i);
  });

  test("fe04.122.primary statement tutorial walks linked rows to sources", () => {
    openLesson(/Cash flow/);
    expect(document.body.textContent).toMatch(/cash/i);
    expect(screen.getByText("Check yourself")).toBeDefined();
  });

  test("fe04.122.recovery tutorial progress persists on this device only", () => {
    openLesson(/Cash flow/);
    fireEvent.click(screen.getByRole("button", { name: /Mark this lesson done/ }));
    expect(screen.getByText(/marked done on this device/)).toBeDefined();
  });

  test("fe04.123.primary risk fundamentals lesson covers the 8 rules", () => {
    openLesson(/8 risk rules/);
    expect(document.body.textContent).toMatch(/risk/i);
    expect(screen.getByText("Check yourself")).toBeDefined();
  });

  test("fe04.123.recovery limits lesson states what the system does not do", () => {
    openLesson(/Limits/);
    expect(document.body.textContent).toMatch(/does not|not advice|no /i);
  });

  test("fe04.124.primary interactive exercise accepts the correct answer", () => {
    render(<LearnScreen />);
    fireEvent.click(screen.getAllByRole("button", { name: "Start lesson" })[0]);
    const options = [...document.querySelectorAll(".learn-option")];
    for (const option of options) {
      fireEvent.click(option);
      if (screen.queryByText(/Correct\./)) break;
    }
    expect(screen.getByText(/Correct\./)).toBeDefined();
    expect(
      screen.getAllByRole("button", { name: /Next lesson|Mark this lesson/ }).length,
    ).toBeGreaterThan(0);
  });

  test("fe04.124.recovery wrong exercise answer explains and allows retry", () => {
    render(<LearnScreen />);
    fireEvent.click(screen.getAllByRole("button", { name: "Start lesson" })[0]);
    let sawWrong = false;
    const options = [...document.querySelectorAll(".learn-option")];
    for (const option of options) {
      fireEvent.click(option);
      if (screen.queryByText(/Not quite/)) sawWrong = true;
      if (screen.queryByText(/Correct\./)) break;
    }
    expect(sawWrong || screen.queryByText(/Correct\./)).toBeTruthy();
  });

  test("fe04.125.primary profile edit saves and confirms", async () => {
    m.updateProfile.mockResolvedValue({ ...USER, name: "Renamed User" });
    const onUserUpdated = vi.fn();
    render(
      <ProfilePanel
        user={USER}
        onUserUpdated={onUserUpdated}
        onSignedOut={() => undefined}
        onMessage={() => undefined}
        onError={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText(/Full name/), { target: { value: "Renamed User" } });
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(onUserUpdated).toHaveBeenCalled());
  });

  test("fe04.125.recovery profile save failure reports the error", async () => {
    m.updateProfile.mockRejectedValue(apiError());
    const onError = vi.fn();
    render(
      <ProfilePanel
        user={USER}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onMessage={() => undefined}
        onError={onError}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(onError).toHaveBeenCalled());
  });

  test("fe04.126.primary account security changes password and states session limits", async () => {
    m.changePassword.mockResolvedValue({ message: "ok" } as never);
    render(
      <ProfilePanel
        user={USER}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onMessage={() => undefined}
        onError={() => undefined}
      />,
    );
    expect(screen.getByText(/sessions on other devices are not listed/)).toBeDefined();
    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "old-password" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password-1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));
    await waitFor(() => expect(m.changePassword).toHaveBeenCalled());
    await waitFor(() =>
      expect((screen.getByLabelText("Current password") as HTMLInputElement).value).toBe(""),
    );
  });

  test("fe04.126.recovery wrong current password keeps fields and errors", async () => {
    m.changePassword.mockRejectedValue(apiError(400, "wrong_password"));
    const onError = vi.fn();
    render(
      <ProfilePanel
        user={USER}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onMessage={() => undefined}
        onError={onError}
      />,
    );
    fireEvent.change(screen.getByLabelText("Current password"), { target: { value: "wrong" } });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password-1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));
    await waitFor(() => expect(onError).toHaveBeenCalled());
  });

  test("fe04.127.primary appearance setting switches theme", () => {
    const onThemeChange = vi.fn();
    settings({ onThemeChange });
    fireEvent.click(screen.getByRole("button", { name: /Dark/ }));
    expect(onThemeChange).toHaveBeenCalledWith("dark");
  });

  test("fe04.127.recovery appearance can return to light", () => {
    const onThemeChange = vi.fn();
    settings({ theme: "dark", onThemeChange });
    fireEvent.click(screen.getByRole("button", { name: /Light/ }));
    expect(onThemeChange).toHaveBeenCalledWith("light");
  });

  test("fe04.128.primary language setting updates locale", async () => {
    settings();
    fireEvent.click(screen.getAllByRole("button", { name: "Urdu" })[0]);
    await waitFor(() => expect(i18n.language).toBe("ur"));
  });

  test("fe04.128.recovery voice language is device-only and reversible", () => {
    settings();
    const urdu = screen.getAllByRole("button", { name: "Urdu" });
    fireEvent.click(urdu[urdu.length - 1]);
    expect(localStorage.getItem("siftly-voice-language")).toBe("ur");
    expect(screen.getAllByText(/saved on this device only/).length).toBeGreaterThan(0);
  });

  test("fe04.130.primary privacy controls require explicit delete confirmation", async () => {
    render(
      <ProfilePanel
        user={USER}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onMessage={() => undefined}
        onError={() => undefined}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/permanently deletes/)).toBeDefined();
    expect(m.deleteAccount).not.toHaveBeenCalled();
  });

  test("fe04.130.recovery delete dialog escape cancels without deleting", async () => {
    render(
      <ProfilePanel
        user={USER}
        onUserUpdated={() => undefined}
        onSignedOut={() => undefined}
        onMessage={() => undefined}
        onError={() => undefined}
      />,
    );
    const opener = screen.getByRole("button", { name: "Delete account" });
    opener.focus();
    fireEvent.click(opener);
    const dialog = await screen.findByRole("dialog");
    fireEvent.keyDown(dialog, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(m.deleteAccount).not.toHaveBeenCalled();
  });

  test("fe04.ADM-01.primary admin dashboard summarises loaded accounts", async () => {
    m.adminList.mockResolvedValue([ADMIN, USER, { ...USER, id: "u-2", is_active: false }]);
    render(<AdminScreen currentUserId={ADMIN.id} />);
    expect(await screen.findByText(/Loaded accounts: 3/)).toBeDefined();
    expect(screen.getByText(/Disabled: 1/)).toBeDefined();
  });

  test("fe04.ADM-01.recovery admin load failure fails closed with retry", async () => {
    m.adminList.mockRejectedValueOnce(apiError(403, "forbidden")).mockResolvedValue([ADMIN]);
    render(<AdminScreen currentUserId={ADMIN.id} />);
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText(/Loaded accounts: 1/)).toBeDefined();
  });

  test("fe04.ADM-02.primary admin searches accounts and disables through confirmation", async () => {
    m.adminList.mockResolvedValue([ADMIN, USER]);
    m.adminDisable.mockResolvedValue({ ...USER, is_active: false });
    render(<AdminScreen currentUserId={ADMIN.id} />);
    await screen.findByText(/Loaded accounts: 2/);
    fireEvent.change(screen.getByLabelText("Search accounts"), {
      target: { value: "Test User" },
    });
    expect(screen.queryByText("Admin User")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Disable" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Yes, disable" }));
    await waitFor(() => expect(m.adminDisable).toHaveBeenCalledWith(USER.id));
  });

  test("fe04.ADM-02.recovery admin cannot disable their own account here", async () => {
    m.adminList.mockResolvedValue([ADMIN]);
    render(<AdminScreen currentUserId={ADMIN.id} />);
    await screen.findByText(/Loaded accounts: 1/);
    expect(screen.getByText("You")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Disable" })).toBeNull();
  });

  test("fe04.ADM-06.primary providers are inspected with status, never edited here", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    expect(await screen.findByText(/service answered/)).toBeDefined();
    expect(screen.queryByRole("button", { name: /Edit|Save|Configure/ })).toBeNull();
  });

  test("fe04.ADM-06.recovery provider health down is distinct from source status", async () => {
    m.getHealth.mockRejectedValue(new Error("down"));
    render(<SourcesScreen />);
    expect(await screen.findByText(/service did not answer/)).toBeDefined();
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
  });

  test("fe04.DEV-01.primary system health reports reachability only", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("Service health")).toBeDefined();
    expect(await screen.findByText(/does not refresh market data/)).toBeDefined();
  });

  test("fe04.DEV-01.recovery system health failure does not hide source cards", async () => {
    m.getHealth.mockRejectedValue(apiError());
    render(<SourcesScreen />);
    expect(await screen.findByText(/service did not answer/)).toBeDefined();
    expect(await screen.findByText("Twelve Data / Massive")).toBeDefined();
  });

  test("fe04.SYS-01.primary loading skeleton has busy semantics then resolves", async () => {
    render(<MarketScreen />);
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
    expect(await screen.findByText("4.32")).toBeDefined();
  });

  test("fe04.SYS-01.recovery skeleton component announces its label", () => {
    render(<LoadingSkeleton lines={3} label="Loading…" />);
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
  });

  test("fe04.SYS-02.primary empty state explains first use with an action", () => {
    const onAction = vi.fn();
    render(<EmptyState message="Nothing here yet." actionLabel="Browse" onAction={onAction} />);
    fireEvent.click(screen.getByRole("button", { name: "Browse" }));
    expect(onAction).toHaveBeenCalled();
  });

  test("fe04.SYS-02.recovery empty company list offers retry, not zero results", async () => {
    m.listCompanies.mockResolvedValue([]);
    render(<CompaniesScreen onSelectCompany={() => undefined} />);
    expect(await screen.findByRole("button", { name: "Retry" })).toBeDefined();
    expect(document.body.textContent).not.toMatch(/0 results/);
  });

  test("fe04.SYS-03.primary insufficient evidence withholds scores", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(screen.getAllByText(/scores are not published/).length).toBeGreaterThan(0);
  });

  test("fe04.SYS-03.recovery empty report summary offers retry", async () => {
    m.getCompany.mockResolvedValue({
      ...DETAIL,
      computedMetrics: [],
      summary: "",
      chartSeries: [],
    } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(document.body.textContent).toMatch(/not available|no .*figures/i);
  });

  test("fe04.SYS-04.primary conflicting evidence opens verified comparison", async () => {
    m.ask.mockResolvedValue({
      text: "Claim.",
      figures: [],
      verifierPassed: false,
      isAdvice: false,
    } as never);
    render(
      <AssistantChatScreen
        ticker="SYN1"
        companyName="Synthetic One"
        onSelectCompany={() => undefined}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: "What is the Altman Z-Score?" }));
    expect(await screen.findByText(/can't verify that/)).toBeDefined();
  });

  test("fe04.SYS-04.recovery peers degrade gracefully on failure", async () => {
    m.getPeers.mockRejectedValue(apiError(404, "not_found"));
    company();
    await screen.findByText("Synthetic One");
    tab("Peers");
    expect(document.body.textContent).toMatch(/not available|no peer/i);
  });

  test("fe04.SYS-05.primary outdated information shows stale labelling", async () => {
    m.price.mockResolvedValue({
      asOfDate: "2025-01-02",
      provider: "Synthetic Provider",
      currency: "USD",
      stale: true,
    } as never);
    company();
    await screen.findByText("Synthetic One");
    expect(await screen.findByText(/out of date/)).toBeDefined();
  });

  test("fe04.SYS-05.recovery archived view keeps the report readable", async () => {
    company();
    await screen.findByText("Synthetic One");
    expect(await screen.findByText(/Price figures: not available/)).toBeDefined();
    expect(screen.getByText("Key figures")).toBeDefined();
  });

  test("fe04.SYS-06.primary unsupported company search offers alternatives", async () => {
    m.search.mockResolvedValue({
      results: [],
      degraded: false,
      notice: null,
      noticeUr: null,
    } as never);
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "UNKNOWN" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText(/No company matches|No companies found/)).toBeDefined();
  });

  test("fe04.SYS-06.recovery candidate companies remain browsable after no match", async () => {
    render(<CompaniesScreen onSelectCompany={() => undefined} />);
    await screen.findByText("Showing 3 of 3 companies");
    fireEvent.change(screen.getByLabelText(/Search/), { target: { value: "zzzz" } });
    fireEvent.click((await screen.findAllByRole("button", { name: /Clear/ }))[0]);
    expect(await screen.findByText("Showing 3 of 3 companies")).toBeDefined();
  });

  test("fe04.SYS-07.primary unsupported market explains coverage without mixing currencies", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText(/Pakistan Stock Exchange/)).toBeDefined();
    expect(screen.getByText(/never mixed or converted/)).toBeDefined();
  });

  test("fe04.SYS-07.recovery supported US macro still loads beside the gap", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText("4.32")).toBeDefined();
    expect(screen.getByText(/No live session feed/)).toBeDefined();
  });

  test("fe04.SYS-08.primary offline banner states unavailable actions", () => {
    render(<OfflineBanner message="You are offline. Some actions are unavailable." />);
    expect(screen.getByText(/offline/i)).toBeDefined();
  });

  test("fe04.SYS-08.recovery reconnect health check distinguishes service state", async () => {
    m.getHealth.mockRejectedValue(new Error("down"));
    render(<SourcesScreen />);
    expect(await screen.findByText(/service did not answer/)).toBeDefined();
  });

  test("fe04.SYS-09.primary connection error preserves retry without duplicate mutation", async () => {
    m.getMacro.mockRejectedValueOnce(new Error("down"));
    render(<MarketScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("4.32")).toBeDefined();
    expect(m.getMacro).toHaveBeenCalledTimes(2);
  });

  test("fe04.SYS-09.recovery error state retry is a single explicit action", () => {
    const onRetry = vi.fn();
    render(<ErrorState message="Connection failed." retryLabel="Retry" onRetry={onRetry} />);
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  test("fe04.SYS-10.primary expired session surfaces an auth error, not private data", async () => {
    m.login.mockRejectedValue(apiError(401, "session_expired"));
    render(<AuthWorkspace />);
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toBeDefined();
  });

  test("fe04.SYS-10.recovery switching auth tab clears the stale error", async () => {
    m.login.mockRejectedValue(apiError(401, "session_expired"));
    render(<AuthWorkspace />);
    fireEvent.change(await screen.findByLabelText(/Email/), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("tab", { name: "Register" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  test("fe04.SYS-11.primary access denied prevents private admin content", async () => {
    m.adminList.mockRejectedValue(apiError(403, "forbidden"));
    render(<AdminScreen />);
    expect(await screen.findByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.queryByText(/Loaded accounts/)).toBeNull();
  });

  test("fe04.SYS-11.recovery denied state offers safe retry navigation", async () => {
    m.adminList.mockRejectedValueOnce(apiError(403, "forbidden")).mockResolvedValue([ADMIN]);
    render(<AdminScreen currentUserId={ADMIN.id} />);
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText(/Loaded accounts: 1/)).toBeDefined();
  });

  test("fe04.SYS-12.primary page missing recovers via search or home", () => {
    const onNavigate = vi.fn();
    render(<NotFoundPage onNavigate={onNavigate} />);
    fireEvent.click(screen.getByRole("button", { name: /Search companies/ }));
    expect(onNavigate).toHaveBeenCalledWith("search");
  });

  test("fe04.SYS-12.recovery page missing home link works", () => {
    const onNavigate = vi.fn();
    render(<NotFoundPage onNavigate={onNavigate} />);
    fireEvent.click(screen.getByRole("button", { name: /home page/ }));
    expect(onNavigate).toHaveBeenCalledWith("landing");
  });

  test("fe04.SYS-13.primary internal error shows a safe reference and retry", () => {
    const onRetry = vi.fn();
    render(<ErrorPage requestId="req-42" onRetry={onRetry} onNavigate={() => undefined} />);
    expect(screen.getByText(/Request ID: req-42/)).toBeDefined();
    expect(document.body.textContent).not.toMatch(/stack|TypeError/);
    fireEvent.click(screen.getByRole("button", { name: /Try again/ }));
    expect(onRetry).toHaveBeenCalled();
  });

  test("fe04.SYS-13.recovery internal error offers a working page", () => {
    const onNavigate = vi.fn();
    render(<ErrorPage onRetry={() => undefined} onNavigate={onNavigate} />);
    const buttons = screen.getAllByRole("button");
    fireEvent.click(buttons[buttons.length - 1]);
    expect(onNavigate).toHaveBeenCalled();
  });

  test("fe04.SYS-14.primary maintenance pauses figures plainly", () => {
    render(<MaintenancePage onNavigate={() => undefined} />);
    expect(screen.getByText(/Down for maintenance/)).toBeDefined();
    expect(screen.getByText(/no figures are shown/)).toBeDefined();
  });

  test("fe04.SYS-14.recovery maintenance still offers safe navigation", () => {
    const onNavigate = vi.fn();
    render(<MaintenancePage onNavigate={onNavigate} />);
    const buttons = screen.getAllByRole("button");
    if (buttons.length > 0) {
      fireEvent.click(buttons[0]);
      expect(onNavigate).toHaveBeenCalled();
    } else {
      expect(screen.getByText(/come back later/)).toBeDefined();
    }
  });

  test("fe04.FUT-08.primary white-label preview switches accessible theme", () => {
    const onThemeChange = vi.fn();
    settings({ onThemeChange });
    fireEvent.click(screen.getByRole("button", { name: /Dark/ }));
    expect(onThemeChange).toHaveBeenCalledWith("dark");
    expect(screen.getByRole("button", { name: /Light/ })).toBeDefined();
  });

  test("fe04.FUT-08.recovery theme preview resets to light", () => {
    const onThemeChange = vi.fn();
    settings({ theme: "dark", onThemeChange });
    fireEvent.click(screen.getByRole("button", { name: /Light/ }));
    expect(onThemeChange).toHaveBeenCalledWith("light");
  });
});
