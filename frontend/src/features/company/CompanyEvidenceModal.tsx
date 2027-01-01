import { useTranslation } from "react-i18next";
import { EvidenceDrawer } from "../../components/EvidenceDrawer";
import { metricSlug } from "../../components/metricGuide";
import type { EvidenceModalState } from "./useCompanyReport";

/** Evidence trace drawer: plain meaning, source, filing/field, formula
 * and inputs for one figure. The raw close is never displayed, and no
 * internal metric/rule code is shown to the user. */
export function CompanyEvidenceModal({
  evidenceModal,
  onClose,
}: {
  evidenceModal: EvidenceModalState;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const slug = evidenceModal.reference ? metricSlug(evidenceModal.reference) : null;
  return (
    <EvidenceDrawer
      onClose={onClose}
      ariaLabel={t("company.evidenceModalTitle")}
      detail={{
        title: evidenceModal.title,
        plainMeaning: slug ? t(`figures.metrics.${slug}.meaning`) : null,
        source: evidenceModal.evidence.source,
        publisher: evidenceModal.evidence.source,
        filingOrField: evidenceModal.evidence.filingOrField,
        exactLocation: evidenceModal.evidence.filingOrField,
        formula: evidenceModal.evidence.formula,
        sourceUrl: evidenceModal.evidence.sourceUrl ?? null,
        linkReason: evidenceModal.evidence.linkReason ?? null,
        inputs: evidenceModal.evidence.inputs,
        factKind: evidenceModal.evidence.factKind
          ? {
              provider_fact: "Provider",
              derived: "Derived",
              project_rule: "Rule",
              user_assumption: "Assumption",
              explanation: "Explanation",
            }[evidenceModal.evidence.factKind]
          : null,
        limitation: t("evidence.defaultLimit"),
        loading: evidenceModal.loading,
      }}
    />
  );
}
