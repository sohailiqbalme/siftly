import { useTranslation } from "react-i18next";
import type { CompanyDetail } from "../../api/types";

/**
 * The 23 report sections (Phase 06): every section is shown with its
 * status — available with its summary, or not available with the
 * reason — and observed facts stay separate from scenarios. Titles
 * come from the snapshot in the screen language (EN/UR).
 */
export function CompanyReportSections({ detail }: { detail: CompanyDetail }) {
  const { t, i18n } = useTranslation();
  const sections = detail.reportSections ?? [];
  if (sections.length === 0) return null;
  const urdu = i18n.language?.startsWith("ur");
  return (
    <section className="panel stack" aria-label={t("report.sectionsHeading")}>
      <h2>{t("report.sectionsHeading")}</h2>
      {detail.freshnessNote ? (
        <p className="muted small">
          {t("report.freshness")}: <bdi>{detail.freshnessNote}</bdi>
        </p>
      ) : null}
      {detail.qualityNote ? (
        <p className="muted small">
          {t("report.quality")}: <bdi>{detail.qualityNote}</bdi>
        </p>
      ) : null}
      <ul>
        {sections.map((section) => (
          <li key={section.sectionId}>
            <bdi>
              {urdu ? section.titleUr : section.titleEn} —{" "}
              {section.kind === "scenario" ? t("report.scenario") : t("report.fact")} —{" "}
              {section.status === "available"
                ? t("report.available")
                : t("report.notAvailableSection")}
              {section.summary ? `: ${section.summary}` : ""}
              {section.reason ? `: ${section.reason}` : ""}
            </bdi>
          </li>
        ))}
      </ul>
    </section>
  );
}
