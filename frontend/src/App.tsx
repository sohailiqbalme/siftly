import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection, normalizeLanguage } from "@siftly/i18n";
import { Icon } from "./components/Icon";
import type { Company } from "./api/apiClient";
import { AnalysisScreen } from "./features/analysis/AnalysisScreen";
import { AssistantScreen } from "./features/assistant/AssistantScreen";
import { VoicePanel } from "./features/assistant/VoicePanel";
import { AuthWorkspace } from "./features/auth/AuthWorkspace";
import { fetchCurrentUser, type UserProfile } from "./features/auth/authClient";
import { CoverPage } from "./features/cover/CoverPage";
import { DocsScreen } from "./features/docs/DocsScreen";
import { EvidenceScreen } from "./features/evidence/EvidenceScreen";
import { ReportScreen } from "./features/evidence/ReportScreen";
import { SearchScreen } from "./features/search/SearchScreen";

type View =
  | "cover"
  | "docs"
  | "search"
  | "analysis"
  | "report"
  | "evidence"
  | "assistant"
  | "voice"
  | "account";

const GATED_VIEWS: View[] = ["search", "analysis", "report", "evidence", "assistant", "voice"];

const VIEW_TITLE_KEYS: Record<View, string | null> = {
  cover: null,
  docs: "nav.docs",
  search: "nav.search",
  analysis: "analysis.heading",
  report: "report.heading",
  evidence: "evidence.heading",
  assistant: "assistant.heading",
  voice: "voice.heading",
  account: "auth.accountAccess",
};

const NAV_VIEWS: { view: View; icon: "home" | "book" | "search" | "user"; labelKey: string }[] = [
  { view: "cover", icon: "home", labelKey: "nav.cover" },
  { view: "docs", icon: "book", labelKey: "nav.docs" },
  { view: "search", icon: "search", labelKey: "nav.search" },
  { view: "account", icon: "user", labelKey: "nav.account" },
];

/** App shell: the cover page is the default view; the documentation is
 * public; search, analysis, report, evidence, assistant and voice need a
 * login (FR-19.9) and show a clear message instead when signed out. */
export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const [view, setView] = useState<View>("cover");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [company, setCompany] = useState<Company | null>(null);
  const [reportId, setReportId] = useState<string | null>(null);
  const [figureId, setFigureId] = useState<string | null>(null);
  const [evidenceReturn, setEvidenceReturn] = useState<"analysis" | "report">("analysis");
  const [gateShown, setGateShown] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const firstViewRef = useRef(true);

  useEffect(() => {
    document.documentElement.dir = getTextDirection(activeLanguage);
    document.documentElement.lang = activeLanguage;
  }, [activeLanguage]);

  // Hydrate the session on startup so the cover call-to-action and the
  // login gates see the signed-in user without opening the account view,
  // and a saved language preference applies on reload.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await fetchCurrentUser();
        if (!active || !loaded) {
          return;
        }
        setUser(loaded);
        if (loaded.language_preference) {
          await i18n.changeLanguage(loaded.language_preference);
        }
      } catch {
        // Unauthenticated visitors stay signed out; the cover stays public.
      }
    })();
    return () => {
      active = false;
    };
  }, [i18n]);

  // One title per view (the cover keeps the plain app title).
  useEffect(() => {
    const titleKey = VIEW_TITLE_KEYS[view];
    document.title = titleKey ? `${t("app.title")} — ${t(titleKey)}` : t("app.title");
  }, [view, t]);

  // Focus moves to the main landmark on every view change so keyboard and
  // screen-reader users land on the new screen. The first render is
  // skipped so loading the page does not steal focus.
  useEffect(() => {
    if (firstViewRef.current) {
      firstViewRef.current = false;
      return;
    }
    mainRef.current?.focus();
  }, [view]);

  const switchLanguage = () => {
    const nextLanguage = activeLanguage === "en" ? "ur" : "en";
    document.documentElement.dir = getTextDirection(nextLanguage);
    document.documentElement.lang = nextLanguage;
    void i18n.changeLanguage(nextLanguage);
  };

  const goTo = (next: View) => {
    if (GATED_VIEWS.includes(next) && !user) {
      setGateShown(true);
      setView("account");
      return;
    }
    setGateShown(false);
    setView(next);
  };

  const handleUserChange = useCallback((nextUser: UserProfile | null) => {
    setUser(nextUser);
    if (nextUser) setGateShown(false);
  }, []);

  const openEvidence = (nextCompany: Company, nextReportId: string, nextFigureId: string) => {
    setCompany(nextCompany);
    setReportId(nextReportId);
    setFigureId(nextFigureId);
    setEvidenceReturn(view === "report" ? "report" : "analysis");
    setView("evidence");
  };

  const selectCompany = (nextCompany: Company) => {
    setCompany(nextCompany);
    setView("analysis");
  };

  return (
    <>
      <a href="#main-content" className="skip-link">
        {t("app.skipToContent")}
      </a>
      <main id="main-content" ref={mainRef} tabIndex={-1}>
        <header>
          <h1>{t("app.title")}</h1>
          <p>{t("app.subtitle")}</p>
          <button type="button" onClick={switchLanguage}>
            {t("app.switchLanguage")}
          </button>
          <nav aria-label={t("nav.mainNavigation")}>
            {NAV_VIEWS.map((item) => (
              <button
                key={item.view}
                type="button"
                aria-current={view === item.view ? "page" : undefined}
                onClick={() => goTo(item.view)}
              >
                <Icon name={item.icon} /> {t(item.labelKey)}
              </button>
            ))}
          </nav>
        </header>

        {view === "cover" ? (
          <CoverPage
            user={user}
            onGoToLogin={() => goTo("account")}
            onGoToSearch={() => goTo("search")}
          />
        ) : null}
        {view === "docs" ? <DocsScreen onBack={() => goTo("cover")} /> : null}
        {view === "account" ? (
          <>
            {gateShown ? (
              <p role="alert">
                <strong>{t("gate.title")}</strong> — {t("gate.message")}
              </p>
            ) : null}
            <AuthWorkspace onUserChange={handleUserChange} />
          </>
        ) : null}
        {view === "search" ? <SearchScreen onSelect={selectCompany} /> : null}
        {view === "analysis" && company ? (
          <AnalysisScreen
            key={company.company_id}
            company={company}
            onOpenReport={() => goTo("report")}
            onOpenEvidence={openEvidence}
            onOpenAssistant={() => goTo("assistant")}
          />
        ) : null}
        {view === "report" && company ? (
          <ReportScreen
            key={company.company_id}
            company={company}
            onOpenEvidence={openEvidence}
            onBack={() => goTo("analysis")}
          />
        ) : null}
        {view === "evidence" && company && reportId && figureId ? (
          <EvidenceScreen
            key={`${company.company_id}:${reportId}:${figureId}`}
            company={company}
            reportId={reportId}
            figureId={figureId}
            onBack={() => goTo(evidenceReturn)}
          />
        ) : null}
        {view === "assistant" && company ? (
          <AssistantScreen
            key={company.company_id}
            company={company}
            onBack={() => goTo("analysis")}
            onOpenVoice={() => goTo("voice")}
          />
        ) : null}
        {view === "voice" && company ? (
          <VoicePanel key={company.company_id} company={company} onBack={() => goTo("assistant")} />
        ) : null}
        {((view === "analysis" || view === "report" || view === "assistant" || view === "voice") &&
          !company) ||
        (view === "evidence" && (!company || !reportId || !figureId)) ? (
          <p role="status">
            {t("app.viewNeedsCompany")}{" "}
            <button type="button" onClick={() => goTo("search")}>
              {t("nav.search")}
            </button>
          </p>
        ) : null}
      </main>
    </>
  );
}
