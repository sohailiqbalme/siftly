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
  const [query, setQuery] = useState("");
  const matches = (name: string, definition: string) => {
    const needle = query.trim().toLowerCase();
    return (
      !needle || name.toLowerCase().includes(needle) || definition.toLowerCase().includes(needle)
    );
  };
  const visibleFormulas = formulas.filter((f) => matches(f.name, f.measures));
  const visibleRules = riskRules.filter((r) => matches(r.name, r.checks));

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
      <label className="ws-field">
        <span>{t("docs.glossarySearchLabel")}</span>
        <input
          type="search"
          value={query}
          maxLength={120}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>
      {visibleFormulas.length === 0 && visibleRules.length === 0 ? (
        <p role="status">{t("docs.glossaryNoMatch")}</p>
      ) : null}
      <div>
        <h3>{t("docs.glossaryFormulas")}</h3>
        <ul className="glossary-terms">
          {visibleFormulas.map((formula) =>
            termButton(`formula-${formula.id}`, formula.name, formula.measures),
          )}
        </ul>
      </div>
      <div>
        <h3>{t("docs.glossaryRiskRules")}</h3>
        <ul className="glossary-terms">
          {visibleRules.map((rule) => termButton(`rule-${rule.id}`, rule.name, rule.checks))}
        </ul>
      </div>
    </div>
  );
}
