import { useState } from "react";
import { useTranslation } from "react-i18next";

type GlossaryFormula = { id: string; name: string; measures: string };
type GlossaryRiskRule = { id: string; name: string; checks: string };

/** Tap-any-term glossary (brief 8.6). Terms and definitions come
 * unchanged from the published catalogue in i18n (docs.formulas /
 * docs.riskRules): a formula term shows what it measures, a risk-rule
 * term shows what it checks. No definition is written here. */
export function GlossaryList() {
  const { t } = useTranslation();
  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as GlossaryFormula[];
  const riskRules = t("docs.riskRules", { returnObjects: true }) as unknown as GlossaryRiskRule[];
  const [openTerm, setOpenTerm] = useState<string | null>(null);

  const termButton = (key: string, name: string, definition: string) => {
    const open = openTerm === key;
    return (
      <li key={key}>
        <button
          type="button"
          className="pill"
          aria-expanded={open}
          onClick={() => setOpenTerm(open ? null : key)}
        >
          {name}
        </button>
        {open ? (
          <p role="status" className="glossary-definition">
            <strong>{name}:</strong> {definition}
          </p>
        ) : null}
      </li>
    );
  };

  return (
    <div className="stack">
      <div>
        <h3>{t("docs.glossaryFormulas")}</h3>
        <ul className="glossary-terms">
          {formulas.map((formula) =>
            termButton(`formula-${formula.id}`, formula.name, formula.measures),
          )}
        </ul>
      </div>
      <div>
        <h3>{t("docs.glossaryRiskRules")}</h3>
        <ul className="glossary-terms">
          {riskRules.map((rule) => termButton(`rule-${rule.id}`, rule.name, rule.checks))}
        </ul>
      </div>
    </div>
  );
}
