import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import type { View } from "../shell/views";

/** About (brief 8.11, standing rule applied): product, method and
 * evaluation targets only — no team or project-identity section.
 * Targets are labelled as targets, never presented as results. */
export function AboutScreen({ onNavigate }: { onNavigate: (view: View) => void }) {
  const { t } = useTranslation();
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  // Same five-step pipeline as Docs and Learn.
  const pipelineSteps = [...steps.slice(0, 4), `${steps[4]} ${steps[5]}`];
  const targets = t("about.targets", { returnObjects: true }) as unknown as string[];

  return (
    <section className="screen stack" aria-label={t("about.heading")}>
      <div className="page-head">
        <h2 className="screen-heading">{t("about.heading")}</h2>
        <p className="muted">{t("about.intro")}</p>
      </div>

      <section aria-label={t("about.productHeading")} className="panel">
        <h3>{t("about.productHeading")}</h3>
        <p>{t("about.productBody")}</p>
        <p role="note">{t("app.educationalNotice")}</p>
      </section>

      <section aria-label={t("about.methodHeading")} className="panel">
        <h3>{t("about.methodHeading")}</h3>
        <p>{t("about.methodIntro")}</p>
        <ol>
          {pipelineSteps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      </section>

      <section aria-label={t("about.evaluationHeading")} className="panel">
        <h3>{t("about.evaluationHeading")}</h3>
        <p>{t("about.evaluationIntro")}</p>
        <ul>
          {targets.map((target) => (
            <li key={target}>{target}</li>
          ))}
        </ul>
      </section>

      <section aria-label={t("about.limitsHeading")} className="panel">
        <h3>{t("about.limitsHeading")}</h3>
        <p>{t("docs.limitsText")}</p>
        <p>{t("about.limitsBody")}</p>
      </section>

      <div className="row">
        <button type="button" className="btn-accent" onClick={() => onNavigate("docs")}>
          <Icon name="document" /> {t("placeholder.goDocs")}
        </button>
        <button type="button" className="btn-ghost" onClick={() => onNavigate("sources")}>
          <Icon name="database" /> {t("footer.method")}
        </button>
        <button type="button" className="btn-ghost" onClick={() => onNavigate("learn")}>
          <Icon name="book" /> {t("footer.learnPath")}
        </button>
        <button type="button" className="btn-ghost" onClick={() => onNavigate("legal-disclosures")}>
          <Icon name="shield" /> {t("footer.disclosures")}
        </button>
      </div>
    </section>
  );
}
