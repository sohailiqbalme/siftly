import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { VerifiedExplanation } from "../../api/apiClient";

export function ExplainPanel({
  explanation,
  focusOnMount,
}: {
  explanation: VerifiedExplanation;
  focusOnMount?: boolean;
}) {
  const { t } = useTranslation();
  const headingRef = useRef<HTMLHeadingElement>(null);

  // When the panel appears on demand (e.g. "Explain this report"), move
  // focus to its heading so keyboard and screen-reader users land on it.
  useEffect(() => {
    if (focusOnMount) {
      headingRef.current?.focus();
    }
  }, [focusOnMount]);

  return (
    <section aria-label={t("analysis.explanationHeading")}>
      <h3 ref={headingRef} tabIndex={focusOnMount ? -1 : undefined}>
        {t("analysis.explanationHeading")}
      </h3>
      <p>{explanation.answer_text}</p>
      {explanation.claims && explanation.claims.length > 0 ? (
        <ul>
          {explanation.claims.map((claim) => (
            <li key={claim.claim_text}>{claim.claim_text}</li>
          ))}
        </ul>
      ) : null}
      {explanation.cited_evidence && explanation.cited_evidence.length > 0 ? (
        <>
          <h4>{t("assistant.citationsHeading")}</h4>
          <ul>
            {explanation.cited_evidence.map((evidence) => (
              <li key={`${evidence.source}-${evidence.filing_or_field}-${evidence.result}`}>
                {evidence.source} — {evidence.filing_or_field} — {evidence.result}
              </li>
            ))}
          </ul>
        </>
      ) : null}
      <p role="note">{t("app.educationalNotice")}</p>
    </section>
  );
}
