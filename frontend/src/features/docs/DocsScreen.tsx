import { useTranslation } from "react-i18next";
import { GlossaryList } from "../../components/GlossaryList";
import { Icon } from "../../components/Icon";

type DocsFormula = {
  id: string;
  name: string;
  measures: string;
  formula: string;
  inputs: string;
  source: string;
  example: string;
  limitations?: string;
  adaptation?: string;
};

type DocsRiskRule = {
  id: string;
  name: string;
  checks: string;
  test: string;
  threshold: "provisional" | "none";
  source: string;
};

/** Group sizes in the i18n order, per docs/04-specs/formulas.md: Growth 2,
 * Profitability 6, Liquidity 2, Leverage 3, Cash flow 3, Efficiency 3,
 * Valuation 4, Named models 3. The i18n catalogue carries no group names,
 * so the groups are structural only — no headings are invented for them. */
const FORMULA_GROUP_SIZES = [2, 6, 2, 3, 3, 3, 4, 3];

function groupFormulas(formulas: DocsFormula[]): DocsFormula[][] {
  const groups: DocsFormula[][] = [];
  let start = 0;
  for (const size of FORMULA_GROUP_SIZES) {
    groups.push(formulas.slice(start, start + size));
    start += size;
  }
  if (start < formulas.length) {
    groups.push(formulas.slice(start));
  }
  return groups;
}

/** Public documentation (FR-21): the 26-formula catalogue in its 8 groups,
 * the 8 risk rules, how the system works, its limits, its references and
 * the tap-any-term glossary. Every formula and rule is rendered unchanged
 * from i18n. Contents entries are buttons that scroll, not hash links:
 * routing is hash-based, so a "#docs-..." link would leave this page. */
export function DocsScreen({ onBack }: { onBack: () => void }) {
  const { t } = useTranslation();
  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as DocsFormula[];
  const riskRules = t("docs.riskRules", { returnObjects: true }) as unknown as DocsRiskRule[];
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  // The brief's pipeline has five steps; the shared howSteps list has
  // six, with Evidence and Explanation as separate items. The docs
  // screen shows them as one step, with both sentences kept word for
  // word.
  const pipelineSteps = [...steps.slice(0, 4), `${steps[4]} ${steps[5]}`];
  const groupNames = t("docs.formulaGroups", { returnObjects: true }) as unknown as string[];
  const formulaGroups = groupFormulas(formulas);
  return (
    <section className="screen" aria-label={t("docs.heading")}>
      <p>
        <button type="button" className="pill" onClick={onBack}>
          <Icon name="back" /> {t("common.back")}
        </button>
      </p>
      <h1 className="screen-heading">{t("docs.heading")}</h1>
      <p className="muted">{t("docs.intro")}</p>

      <div className="docs-grid">
        <nav className="glass-panel docs-toc stack" aria-label={t("docs.contentsHeading")}>
          <h2>{t("docs.contentsHeading")}</h2>
          <ul className="stack">
            {(
              [
                ["docs-how", "docs.howHeading"],
                ["docs-formulas", "docs.formulasHeading"],
                ["docs-risk-rules", "docs.riskRulesHeading"],
                ["docs-limits", "docs.limitsHeading"],
                ["docs-references", "docs.referencesHeading"],
                ["docs-glossary", "docs.glossaryHeading"],
              ] as const
            ).map(([sectionId, labelKey]) => (
              <li key={sectionId}>
                <button
                  type="button"
                  onClick={() =>
                    document
                      .getElementById(sectionId)
                      ?.scrollIntoView({ behavior: "smooth", block: "start" })
                  }
                >
                  {t(labelKey)}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <div className="stack">
          <section id="docs-how" aria-label={t("docs.howHeading")}>
            <h2>{t("docs.howHeading")}</h2>
            <ol>
              {pipelineSteps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </section>

          <section id="docs-formulas" aria-label={t("docs.formulasHeading")}>
            <h2>{t("docs.formulasHeading")}</h2>
            <p>{t("docs.formulasIntro")}</p>
            {formulaGroups.map((group, groupIndex) => (
              <div key={groupIndex}>
                <h3>{groupNames[groupIndex] ?? ""}</h3>
                <div className="card-grid" data-group={groupIndex + 1}>
                  {group.map((formula) => (
                    <article key={formula.id} id={`formula-${formula.id}`} className="panel">
                      <h4>{formula.name}</h4>
                      <dl>
                        <dt>{t("docs.whatItMeasures")}</dt>
                        <dd>{formula.measures}</dd>
                        <dt>{t("docs.formula")}</dt>
                        <dd className="number">{formula.formula}</dd>
                        <dt>{t("docs.inputs")}</dt>
                        <dd>{formula.inputs}</dd>
                        <dt>{t("docs.source")}</dt>
                        <dd>{formula.source}</dd>
                        <dt>{t("docs.example")}</dt>
                        <dd>
                          {formula.example} {t("docs.exampleNote")}
                        </dd>
                        {formula.limitations ? (
                          <>
                            <dt>{t("docs.limitations")}</dt>
                            <dd>{formula.limitations}</dd>
                          </>
                        ) : null}
                        {formula.adaptation ? (
                          <>
                            <dt>{t("docs.adaptation")}</dt>
                            <dd>{formula.adaptation}</dd>
                          </>
                        ) : null}
                      </dl>
                    </article>
                  ))}
                </div>
              </div>
            ))}
          </section>

          <section id="docs-risk-rules" aria-label={t("docs.riskRulesHeading")}>
            <h2>{t("docs.riskRulesHeading")}</h2>
            <p>{t("docs.riskRulesIntro")}</p>
            <div className="card-grid">
              {riskRules.map((rule) => (
                <article key={rule.id} id={`rule-${rule.id}`} className="panel">
                  <h3>{rule.name}</h3>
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
            </div>
          </section>

          <section id="docs-limits" aria-label={t("docs.limitsHeading")}>
            <h2>{t("docs.limitsHeading")}</h2>
            <p>{t("docs.limitsText")}</p>
            <p role="note">{t("app.educationalNotice")}</p>
          </section>

          <section id="docs-references" aria-label={t("docs.referencesHeading")}>
            <h2>{t("docs.referencesHeading")}</h2>
            <p>{t("docs.referencesText")}</p>
          </section>

          <section id="docs-glossary" aria-label={t("docs.glossaryHeading")}>
            <h2>{t("docs.glossaryHeading")}</h2>
            <p>{t("docs.glossaryIntro")}</p>
            <GlossaryList />
          </section>
        </div>
      </div>
    </section>
  );
}
