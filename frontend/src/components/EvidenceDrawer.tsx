import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { useDialogFocus } from "./useDialogFocus";
import { NavSvg } from "../features/shell/NavSvg";

export interface EvidenceTraceDetail {
  title: string;
  valueText?: string;
  unitText?: string;
  statusLabel?: string;
  periodEnd?: string | null;
  filingDate?: string | null;
  source: string;
  filingOrField: string;
  sourceUrl?: string | null;
  formula?: string | null;
  substitution?: string | null;
  inputs?: Record<string, string>;
  limitation?: string | null;
  restatedNote?: string | null;
  loading?: boolean;
  /** Plain-language meaning of the figure (localised by the caller). */
  plainMeaning?: string | null;
  publisher?: string | null;
  /** Exact section/field location inside the original document. */
  exactLocation?: string | null;
  transformations?: string | null;
  roundingNote?: string | null;
  assumptions?: string | null;
  applicability?: string | null;
  freshness?: string | null;
  /** Canonical document to open when the deep link cannot be verified. */
  fallbackUrl?: string | null;
  factKind?: string | null;
  linkLabel?: "access_restricted" | "provider_unavailable" | "deep_link_failed" | null;
  /** Plain reason no source link is shown (unresolved/restricted). */
  linkReason?: string | null;
}

const AUTHORIZED_EVIDENCE_HOSTS = ["sec.gov", "psx.com.pk", "treasury.gov", "bls.gov", "bea.gov"];

function isSafeEvidenceUrl(raw: string | null | undefined): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw.trim());
    if (parsed.protocol !== "https:") return null;
    const host = parsed.hostname.toLowerCase();
    return AUTHORIZED_EVIDENCE_HOSTS.some((d) => host === d || host.endsWith(`.${d}`))
      ? parsed.toString()
      : null;
  } catch {
    return null;
  }
}

/**
 * Accessible evidence drawer: opens from landing figures, metric cells,
 * or assistant citations to trace reported/calculated status, period,
 * source record, formula, inputs, and limitations. Returns focus on dismissal.
 */
export function EvidenceDrawer({
  detail,
  onClose,
  ariaLabel,
}: {
  detail: EvidenceTraceDetail;
  onClose: () => void;
  ariaLabel?: string;
}) {
  const { t, i18n } = useTranslation();
  const drawerRef = useDialogFocus<HTMLDivElement>(onClose);
  const inputEntries = Object.entries(detail.inputs ?? {}).filter(
    ([key]) => key !== "share_price" && !key.endsWith(".share_price"),
  );

  return (
    <div
      className="drawer-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={drawerRef}
        tabIndex={-1}
        className="evidence-drawer"
        role="dialog"
        aria-modal="true"
        aria-label={ariaLabel ?? `${t("evidence.drawerTitle")}: ${detail.title}`}
        dir={i18n.language === "ur" ? "rtl" : "ltr"}
      >
        <div className="spread">
          <span className="kicker">{t("evidence.drawerTitle")}</span>
          <button type="button" className="round" aria-label={t("common.close")} onClick={onClose}>
            <span aria-hidden="true">×</span>
          </button>
        </div>

        <h2 className="drawer-title">{detail.title}</h2>
        {/* Screen-reader announcement (P03-032): opening the panel, and
            loading finishing, announces figure + value + source once,
            politely, without moving focus. Link-fallback notes below
            carry their own role="status". Real screen-reader evidence
            remains a separate blocked gate. */}
        <p
          className="visually-hidden"
          role="status"
          aria-live="polite"
          aria-atomic="true"
          data-testid="evidence-announcement"
        >
          {detail.loading
            ? t("evidence.loading")
            : t("evidence.announcement", {
                title: detail.title,
                value: detail.valueText ?? t("analysis.notAvailable"),
                source: detail.source || t("analysis.notAvailable"),
              })}
        </p>
        <div className="drawer-section">
          <p className="tiny">{t("evidence.plainMeaning")}</p>
          <p className="small">{detail.plainMeaning ?? t("analysis.notAvailable")}</p>
        </div>

        {detail.valueText ? (
          <div className="drawer-value-row">
            <strong className="mono drawer-value" data-numeric="">
              <bdi>{detail.valueText}</bdi>
            </strong>
            {detail.unitText ? <span className="muted small">{detail.unitText}</span> : null}
          </div>
        ) : null}

        {detail.loading ? (
          <p className="muted small" aria-hidden="true">
            {t("evidence.loading")}
          </p>
        ) : null}

        <dl className="drawer-meta-grid">
          <div>
            <dt>{t("evidence.source")}</dt>
            <dd>{detail.source || t("analysis.notAvailable")}</dd>
          </div>
          <div>
            <dt>{t("evidence.filing")}</dt>
            <dd>{detail.filingOrField || t("analysis.notAvailable")}</dd>
          </div>
          <div>
            <dt>{t("evidence.result")}</dt>
            <dd>{detail.valueText ?? t("analysis.notAvailable")}</dd>
          </div>
          <div>
            <dt>{t("evidence.publisher")}</dt>
            <dd>{detail.publisher ?? detail.source ?? t("analysis.notAvailable")}</dd>
          </div>
          <div>
            <dt>{t("evidence.exactLocation")}</dt>
            <dd>{detail.exactLocation ?? detail.filingOrField ?? t("analysis.notAvailable")}</dd>
          </div>
          {detail.factKind ? (
            <div>
              <dt>{t("evidence.factKind")}</dt>
              <dd>{t(`evidence.fact${detail.factKind}`)}</dd>
            </div>
          ) : null}
          <div>
            <dt>{t("evidence.statusLabel")}</dt>
            <dd>{detail.statusLabel ?? t("analysis.notAvailable")}</dd>
          </div>
          <div>
            <dt>{t("evidence.periodLabel")}</dt>
            <dd>
              {detail.periodEnd
                ? formatIsoDate(detail.periodEnd, i18n.language)
                : t("analysis.notAvailable")}
            </dd>
          </div>
          <div>
            <dt>{t("cover.fe06ConceptFilingDateLabel")}</dt>
            <dd>
              {detail.filingDate
                ? formatIsoDate(detail.filingDate, i18n.language)
                : t("analysis.notAvailable")}
            </dd>
          </div>
          <div>
            <dt>{t("evidence.unitLabel")}</dt>
            <dd>{detail.unitText ?? t("analysis.notAvailable")}</dd>
          </div>
          <div>
            <dt>{t("evidence.freshness")}</dt>
            <dd>
              {detail.freshness ??
                (detail.filingDate
                  ? formatIsoDate(detail.filingDate, i18n.language)
                  : t("analysis.notAvailable"))}
            </dd>
          </div>
        </dl>

        {(() => {
          const safeUrl = isSafeEvidenceUrl(detail.sourceUrl);
          const fallbackUrl = safeUrl ? null : isSafeEvidenceUrl(detail.fallbackUrl);
          const href = safeUrl ?? fallbackUrl;
          if (!href) {
            return (
              <p role="status" className="small muted">
                {detail.linkReason
                  ? t("evidence.noLinkNote", { reason: detail.linkReason })
                  : detail.sourceUrl
                    ? t("evidence.linkFallbackNote")
                    : t("evidence.noLinkNote", {
                        reason: t("evidence.noLinkReasonDefault"),
                      })}
              </p>
            );
          }
          const noteKey =
            detail.linkLabel === "access_restricted"
              ? "evidence.accessRestrictedNote"
              : detail.linkLabel === "provider_unavailable"
                ? "evidence.providerUnavailableNote"
                : fallbackUrl
                  ? "evidence.linkFallbackNote"
                  : null;
          return (
            <>
              <p>
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="drawer-source-link"
                >
                  <span>{t("cover.fe06ConceptOpenOriginal")}</span>
                  <NavSvg name="arrow-up-right" size={16} />
                </a>
              </p>
              {noteKey ? (
                <p role="status" className="small muted">
                  {t(noteKey)}
                </p>
              ) : null}
            </>
          );
        })()}

        {detail.formula ? (
          <div className="drawer-section">
            <p className="tiny">{t("evidence.formula")}</p>
            <pre className="drawer-formula mono">{detail.formula}</pre>
          </div>
        ) : null}

        {detail.substitution ? (
          <div className="drawer-section">
            <p className="tiny">{t("cover.fe06ConceptSubstitutionLabel")}</p>
            <pre className="drawer-formula mono">{detail.substitution}</pre>
          </div>
        ) : null}

        {detail.restatedNote ? <p className="small muted">{detail.restatedNote}</p> : null}

        {inputEntries.length > 0 ? (
          <div className="drawer-section">
            <p className="tiny">{t("evidence.inputs")}</p>
            <div
              className="table-scroll"
              role="region"
              aria-label={t("evidence.inputs")}
              tabIndex={0}
            >
              <table className="data-table">
                <tbody>
                  {inputEntries.map(([key, val]) => (
                    <tr key={key}>
                      <th scope="row">{key.replaceAll("_", " ")}</th>
                      <td className="number" data-numeric="">
                        <bdi>
                          {/^\d{4}-\d{2}-\d{2}/.test(val) ? formatIsoDate(val, i18n.language) : val}
                        </bdi>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}

        {detail.transformations ? (
          <div className="drawer-section">
            <p className="tiny">{t("evidence.transformations")}</p>
            <p className="small muted">{detail.transformations}</p>
          </div>
        ) : null}
        <div className="drawer-section">
          <p className="tiny">{t("evidence.rounding")}</p>
          <p className="small muted">{detail.roundingNote ?? t("evidence.defaultRounding")}</p>
        </div>
        <div className="drawer-section">
          <p className="tiny">{t("evidence.assumptions")}</p>
          <p className="small muted">{detail.assumptions ?? t("evidence.defaultAssumptions")}</p>
        </div>
        <div className="drawer-section">
          <p className="tiny">{t("evidence.applicability")}</p>
          <p className="small muted">
            {detail.applicability ?? t("evidence.defaultApplicability")}
          </p>
        </div>
        <div className="drawer-section drawer-limits">
          <p className="tiny">{t("evidence.limitsLabel")}</p>
          <p className="small muted">{detail.limitation ?? t("evidence.defaultLimit")}</p>
        </div>
      </div>
    </div>
  );
}
