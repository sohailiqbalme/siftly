import { useTranslation } from "react-i18next";
import { EvidenceDrawer } from "../../components/EvidenceDrawer";
import type { EvidenceModalState } from "./useCompanyReport";

/** Evidence trace drawer: source, filing/field, formula and inputs
 * for one figure. The raw close is never displayed (D99). */
export function CompanyEvidenceModal({
  evidenceModal,
  onClose,
}: {
  evidenceModal: EvidenceModalState;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  return (
    <EvidenceDrawer
      onClose={onClose}
      ariaLabel={t("company.evidenceModalTitle")}
      detail={{
        title: evidenceModal.title,
        source: evidenceModal.evidence.source,
        filingOrField: evidenceModal.evidence.filingOrField,
        formula: evidenceModal.evidence.formula,
        inputs: evidenceModal.evidence.inputs,
        limitation: evidenceModal.reference
          ? `${t("figures.reference")}: ${evidenceModal.reference} — ${t("evidence.defaultLimit")}`
          : t("evidence.defaultLimit"),
        loading: evidenceModal.loading,
      }}
    />
  );
}
