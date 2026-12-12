import { useTranslation } from "react-i18next";
import type { CompanyExplanation } from "../../api/client";
import type { CompanyDetail } from "../../api/types";
import { Icon } from "../../components/Icon";
import { CompanyFairValueSection } from "./CompanyFairValueSection";
import { CompanyScoresSection } from "./CompanyScoresSection";
import { CompanySummarySection } from "./CompanySummarySection";
import type { CompanyTab } from "./CompanyTabs";

/** Right rail: scores, fair value, summary, ask-the-desk and the
 * evidence-trace entry point. */
export function CompanyRightRail({
  detail,
  explanation,
  explainState,
  handleExplain,
  handleRetry,
  onOpenAssistant,
  setTab,
}: {
  detail: CompanyDetail;
  explanation: CompanyExplanation | null;
  explainState: "idle" | "loading" | "error";
  handleExplain: () => void;
  handleRetry: () => void;
  onOpenAssistant: (ticker: string) => void;
  setTab: (tab: CompanyTab) => void;
}) {
  const { t } = useTranslation();
  return (
    <aside className="right-rail">
      <CompanyScoresSection detail={detail} />
      <CompanyFairValueSection detail={detail} />
      <CompanySummarySection
        detail={detail}
        explanation={explanation}
        explainState={explainState}
        handleExplain={handleExplain}
        handleRetry={handleRetry}
      />
      <section className="panel stack" aria-label={t("company.askDesk")}>
        <h2>{t("company.askDesk")}</h2>
        <p className="muted">{t("assistant.guardrails")}</p>
        <div>
          <button
            type="button"
            className="btn-accent"
            onClick={() => onOpenAssistant(detail.ticker)}
          >
            <Icon name="message" /> {t("company.askDesk")}
          </button>
        </div>
      </section>
      <section className="panel stack" aria-label={t("company.evidenceTraceHeading")}>
        <h2>{t("company.evidenceTraceHeading")}</h2>
        <p className="muted">{t("company.evidenceTraceBody")}</p>
        <div>
          <button type="button" className="pill" onClick={() => setTab("evidence")}>
            {t("company.openEvidence")}
          </button>
        </div>
      </section>
    </aside>
  );
}
