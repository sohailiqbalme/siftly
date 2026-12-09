import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";

type DocsFormula = {
  id: string;
  name: string;
  measures: string;
  formula: string;
  inputs: string;
  source: string;
  example: string;
};

type DocsRiskRule = {
  id: string;
  name: string;
  checks: string;
  test: string;
  threshold: "provisional" | "none";
  source: string;
};

/** Public documentation (FR-21): the 26-formula catalogue, the 8 risk
 * rules, how the system works, its limits and its references. */
export function DocsScreen({ onBack }: { onBack?: () => void }) {
  const { t } = useTranslation();
  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as DocsFormula[];
  const riskRules = t("docs.riskRules", { returnObjects: true }) as unknown as DocsRiskRule[];
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  return (
    <section aria-label={t("docs.heading")}>
      {onBack ? (
        <p>
          <button type="button" onClick={onBack}>
            <Icon name="back" /> {t("common.back")}
          </button>
        </p>
      ) : null}
      <h2>{t("docs.heading")}</h2>
      <p>{t("docs.intro")}</p>

      <nav aria-label={t("docs.contentsHeading")}>
        <h3>{t("docs.contentsHeading")}</h3>
        <ul>
          <li>
            <a href="#docs-formulas">{t("docs.formulasHeading")}</a>
          </li>
          {formulas.map((formula) => (
            <li key={formula.id}>
              <a href={`#formula-${formula.id}`}>{formula.name}</a>
            </li>
          ))}
          <li>
            <a href="#docs-risk-rules">{t("docs.riskRulesHeading")}</a>
          </li>
          {riskRules.map((rule) => (
            <li key={rule.id}>
              <a href={`#rule-${rule.id}`}>{rule.name}</a>
            </li>
          ))}
        </ul>
      </nav>

      <h3>{t("docs.howHeading")}</h3>
      <ol>
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>

      <h3 id="docs-formulas">{t("docs.formulasHeading")}</h3>
      <p>{t("docs.formulasIntro")}</p>
      {formulas.map((formula) => (
        <article key={formula.id} id={`formula-${formula.id}`}>
          <h4>
            {formula.name} ({formula.id})
          </h4>
          <dl>
            <dt>{t("docs.whatItMeasures")}</dt>
            <dd>{formula.measures}</dd>
            <dt>{t("docs.formula")}</dt>
            <dd>{formula.formula}</dd>
            <dt>{t("docs.inputs")}</dt>
            <dd>{formula.inputs}</dd>
            <dt>{t("docs.source")}</dt>
            <dd>{formula.source}</dd>
            <dt>{t("docs.example")}</dt>
            <dd>
              {formula.example} {t("docs.exampleNote")}
            </dd>
          </dl>
        </article>
      ))}

      <h3 id="docs-risk-rules">{t("docs.riskRulesHeading")}</h3>
      <p>{t("docs.riskRulesIntro")}</p>
      {riskRules.map((rule) => (
        <article key={rule.id} id={`rule-${rule.id}`}>
          <h4>
            {rule.name} ({rule.id})
          </h4>
          <dl>
            <dt>{t("docs.whatItChecks")}</dt>
            <dd>{rule.checks}</dd>
            <dt>{t("docs.test")}</dt>
            <dd>{rule.test}</dd>
            <dt>{t("docs.threshold")}</dt>
            <dd>
              {rule.threshold === "provisional"
                ? t("docs.thresholdProvisional")
                : t("docs.thresholdNone")}
            </dd>
            <dt>{t("docs.source")}</dt>
            <dd>{rule.source}</dd>
          </dl>
        </article>
      ))}

      <h3>{t("docs.limitsHeading")}</h3>
      <p>{t("docs.limitsText")}</p>
      <p role="note">{t("app.educationalNotice")}</p>

      <h3>{t("docs.referencesHeading")}</h3>
      <p>{t("docs.referencesText")}</p>
    </section>
  );
}
