import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { useDialogFocus } from "../../components/useDialogFocus";
import type { EvidenceModalState } from "./useCompanyReport";

/** Evidence trace modal: source, filing/field, formula and inputs
 * for one figure. The raw close is never displayed (D99). */
export function CompanyEvidenceModal({
  evidenceModal,
  onClose,
}: {
  evidenceModal: EvidenceModalState;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation();
  const dialogRef = useDialogFocus<HTMLDivElement>(onClose);
  return (
    <div
      ref={dialogRef}
      tabIndex={-1}
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label={t("company.evidenceModalTitle")}
    >
      <div className="modal-glass stack">
        <div className="row-between">
          <h2>{evidenceModal.title}</h2>
          <button type="button" className="pill" onClick={onClose}>
            {t("company.closeModal")}
          </button>
        </div>
        <p className="small muted">{t("company.evidenceModalTitle")}</p>
        {evidenceModal.reference ? (
          <p className="small muted">
            {t("figures.reference")}: <bdi>{evidenceModal.reference}</bdi>
          </p>
        ) : null}
        {evidenceModal.loading ? (
          <p className="small muted">{t("company.loadingEvidence")}</p>
        ) : null}
        <div className="stack">
          <p>
            <strong>{evidenceModal.evidence.source}</strong> ·{" "}
            <span className="muted">{evidenceModal.evidence.filingOrField}</span>
          </p>
          {evidenceModal.evidence.formula ? (
            <p className="panel small">
              <code>{evidenceModal.evidence.formula}</code>
            </p>
          ) : null}
          {Object.keys(evidenceModal.evidence.inputs).length > 0 ? (
            <div className="table-scroll">
              <table className="data-table">
                <tbody>
                  {/* D99 defence in depth: the raw close is never
                      displayed, even if an older payload carries a
                      share_price evidence input. Provenance keys
                      (share_price_provider, trade date, ...) stay. */}
                  {Object.entries(evidenceModal.evidence.inputs)
                    .filter(([key]) => key !== "share_price" && !key.endsWith(".share_price"))
                    .map(([key, val]) => (
                      <tr key={key}>
                        <th>{key.replaceAll("_", " ")}</th>
                        <td className="number">
                          {/^\d{4}-\d{2}-\d{2}/.test(val) ? formatIsoDate(val, i18n.language) : val}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="small muted">{t("company.noEvidenceDetail")}</p>
          )}
        </div>
      </div>
    </div>
  );
}
